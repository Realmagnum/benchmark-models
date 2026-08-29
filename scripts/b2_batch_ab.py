# -*- coding: utf-8 -*-
"""B2 (TASKS B2): контроль -b 4096 -ub 4096 в ncmoe-режиме.
A/B: (A) -b 2048 -ub 512  (конфиг B1-свипа) vs (B) -b 4096 -ub 4096 (заявка PP 93->475 t/s).
Модель UD-Q4_K_XL, ncmoe=16, -c 32768, q8_0 KV, MTP n3, thinking off,
cache_prompt=false + уникальный маркер (ГРАБЛИ 15), locked-клок (ставится сам).
Длинный RU-промпт (~2k ток) для честного PP.
"""
import json, os, re, socket, subprocess, sys, time, urllib.request

PORT = 8110
BASE = "http://127.0.0.1:%d" % PORT
SERVER = r"D:\!Projects\benchmark-models\runtime-mainline\build-cu12\bin\Release\llama-server.exe"
MODEL = r"D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/Qwen3.6-35B-A3B-MTP-UD-Q4_K_XL.gguf"
LOGDIR = r"D:\!Projects\benchmark-models\scripts"
RESULTS = r"D:\!Projects\benchmark-models\RESULTS"
OUT = os.path.join(LOGDIR, "b2_batch_ab_results.jsonl")
N_PREDICT = 256
RUNS = 3

PARA = ("Золотое кольцо России - это знаменитый туристический маршрут, проходящий по древним городам "
        "Северо-Восточной Руси. Сергиев Посад славится Троице-Сергиевой лаврой, Переславль-Залесский - "
        "Спасо-Преображенским собором и музеем утюга, Ростов Великий - кремлём и звонницами, Ярославль - "
        "храмами XVII века на стрелке Волги и Которосли, Кострома - Ипатьевским монастырём и пожарной каланчой. "
        "В Суздале сохранились белокаменные церкви и деревянные дома, во Владимире - Успенский и Дмитриевский "
        "соборы, а в Иванове туристов встречают конструктивистские кварталы. Маршрут удобно проходить на "
        "машине или на туристическом автобусе за пять-семь дней, останавливаясь в каждом городе на одну ночь. "
        "Местная кухня порадует щами, кашей, медовухой и знаменитыми ростовскими огурцами. ")

def http(path, payload=None, timeout=600):
    req = urllib.request.Request(BASE + path)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, data, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

def kill_server():
    out = subprocess.check_output(["netstat", "-ano"], text=True, errors="ignore")
    pids = set()
    for line in out.splitlines():
        if ":%d " % PORT in line and "LISTENING" in line:
            pids.add(line.split()[-1])
    for pid in pids:
        subprocess.run(["taskkill", "/F", "/PID", pid], capture_output=True)
    if pids:
        time.sleep(5)

def start_server(batch, ubatch, tag):
    logf = open(os.path.join(LOGDIR, "b2_llama_%s.log" % tag), "w", encoding="utf-8")
    env = dict(os.environ)
    env["PATH"] = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;" + env.get("PATH", "")
    args = [SERVER, "-m", MODEL, "--alias", "local", "-ngl", "999", "-ncmoe", "16",
            "-c", "32768", "-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on", "-t", "12",
            "-b", str(batch), "-ub", str(ubatch),
            "--spec-type", "draft-mtp", "--spec-draft-n-min", "1", "--spec-draft-n-max", "3",
            "--chat-template-kwargs", '{"enable_thinking":false}',
            "--host", "127.0.0.1", "--port", str(PORT)]
    subprocess.Popen(args, stdout=logf, stderr=subprocess.STDOUT, env=env)
    for _ in range(240):
        time.sleep(5)
        try:
            http("/health", timeout=5)
            return True
        except Exception:
            pass
    return False

def vram_mb():
    out = subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader"],
                                  text=True, errors="ignore")
    m = re.search(r"(\d+)\s*MiB", out)
    return int(m.group(1)) if m else -1

def measure(tag, prompt):
    marker = "%s-%d" % (tag, int(time.time() * 1000))
    full = prompt + "\nМаркер %s. Теперь коротко перескажи основные города маршрута." % marker
    res = http("/completion", {"prompt": full, "n_predict": N_PREDICT,
                               "cache_prompt": False, "temperature": 0.7}, timeout=900)
    t = res.get("timings", {})
    return {"tag": tag, "pred_n": t.get("predicted_n"), "prompt_n": t.get("prompt_n"),
            "tg": round(t.get("predicted_per_second", 0), 2),
            "pp": round(t.get("prompt_per_second", 0), 2),
            "pp_ms": t.get("prompt_eval_ms"), "stop_type": res.get("stop_type"),
            "content_len": len(res.get("content", ""))}

def main():
    subprocess.run(["nvidia-smi", "--lock-gpu-clocks=2800"], capture_output=True)
    print("clocks locked", flush=True)
    prompt = PARA * 40  # ~2k токенов RU
    for cfg in [("A_b2048_ub512", 2048, 512), ("B_b4096_ub4096", 4096, 4096)]:
        tag, batch, ubatch = cfg
        kill_server()
        ok = start_server(batch, ubatch, tag)
        if not ok:
            rec = {"cfg": tag, "error": "server_not_ready"}
            print(json.dumps(rec, ensure_ascii=False), flush=True)
            open(OUT, "a", encoding="utf-8").write(json.dumps(rec) + "\n")
            continue
        time.sleep(10)
        vram = vram_mb()
        for i in range(RUNS):
            try:
                m = measure("%s-run%d" % (tag, i), prompt)
                m["cfg"] = tag; m["batch"] = batch; m["ubatch"] = ubatch; m["vram_mb"] = vram
                print(json.dumps(m, ensure_ascii=False), flush=True)
                open(OUT, "a", encoding="utf-8").write(json.dumps(m) + "\n")
            except Exception as e:
                print("measure error:", repr(e), flush=True)
        kill_server()
    print("B2 AB DONE", flush=True)

if __name__ == "__main__":
    main()
