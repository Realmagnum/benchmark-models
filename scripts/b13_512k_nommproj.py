# -*- coding: utf-8 -*-
"""B13: 512k БЕЗ mmproj (TASKS B13).
Гипотеза: mmproj-F32 занимает ~1.7 ГБ VRAM; без него fit держит больше весов
в VRAM на 512k-конфиге (fit-резерв KV вытесняет веса в RAM) -> TG выше.
Схема (как B11, но БЕЗ mmproj): --fit on --fit-ctx 262144, -c 524288, -np 2,
q4_0 KV, БЕЗ -ngl (правило fit!), MTP n-max 2 (лучший по B11).
Глубокий префикс ~50k, уникальный маркер против LCP-кэша, cache_prompt=false,
locked 2800. Новый билд HEAD 50f068f.
Сравнение с B11 (с mmproj): nmax2 TG mean 45.3 (49.3/42.8/43.9), PP 1282.
"""
import json, os, socket, subprocess, sys, time, urllib.request

PORT = 8110
BASE = "http://127.0.0.1:%d" % PORT
SERVER = r"D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12\bin\llama-server.exe"
MODEL = r"D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf"
LOGDIR = r"D:\!Projects\benchmark-models\scripts"
OUT = os.path.join(LOGDIR, "b13_512k_nommproj_results.jsonl")
DEPTH = 50000          # глубина префикса (токенов)
N_PREDICT = 256
RUNS = 3

def http(path, payload=None, timeout=1800):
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

def start_server():
    logf = open(os.path.join(LOGDIR, "b13_llama_nommproj.log"), "w", encoding="utf-8")
    env = dict(os.environ)
    env["PATH"] = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;" + env.get("PATH", "")
    args = [SERVER, "-m", MODEL, "--alias", "local",
            "--fit", "on", "--fit-ctx", "262144",
            "-c", "524288", "-np", "2", "-ctk", "q4_0", "-ctv", "q4_0",
            "-fa", "on", "-t", "12", "-b", "2048", "-ub", "512",
            "--jinja",
            "--spec-type", "draft-mtp", "--spec-draft-n-min", "1", "--spec-draft-n-max", "2",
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

def measure(tag, deep_prompt):
    res = http("/completion", {"prompt": deep_prompt, "n_predict": N_PREDICT,
                               "cache_prompt": False, "temperature": 0.7}, timeout=3600)
    t = res.get("timings", {})
    return {"tag": tag, "prompt_n": t.get("prompt_n"), "pred_n": t.get("predicted_n"),
            "tg": round(t.get("predicted_per_second", 0), 2),
            "pp": round(t.get("prompt_per_second", 0), 2),
            "stop_type": res.get("stop_type"), "content_len": len(res.get("content", ""))}

def main():
    subprocess.run(["nvidia-smi", "--lock-gpu-clocks=2800"], capture_output=True)
    print("clocks locked", flush=True)
    marker = "B13_%d%d" % (os.getpid(), int(time.time()))
    reps = DEPTH // 10
    deep = (marker + ". " + "The quick brown fox jumps over the lazy dog. " * reps +
            "\n\nQuestion: Summarize the key points in Russian.")
    kill_server()
    ok = start_server()
    if not ok:
        print(json.dumps({"tag": "server_not_ready"}, ensure_ascii=False), flush=True)
        open(OUT, "a", encoding="utf-8").write(json.dumps({"tag": "server_not_ready"}) + "\n")
        return
    time.sleep(10)
    for i in range(RUNS):
        try:
            m = measure("nommproj-run%d" % i, deep)
            print(json.dumps(m, ensure_ascii=False), flush=True)
            open(OUT, "a", encoding="utf-8").write(json.dumps(m) + "\n")
        except Exception as e:
            print("measure error:", repr(e), flush=True)
            open(OUT, "a", encoding="utf-8").write(json.dumps({"tag": "run%d" % i, "error": repr(e)}) + "\n")
    print("B13 DONE", flush=True)

if __name__ == "__main__":
    main()
