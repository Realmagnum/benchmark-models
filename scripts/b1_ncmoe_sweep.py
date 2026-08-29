# -*- coding: utf-8 -*-
"""B1: ncmoe-sweep для UD-Q4_K_XL (TASKS B1). Свип -ncmoe N @ короткий контекст,
locked-клок, thinking off, cache_prompt=false (ГРАБЛИ №15), уникальный маркер."""
import json, os, socket, subprocess, sys, time, urllib.request

PORT = 8110
BASE = "http://127.0.0.1:%d" % PORT
SERVER = r"D:\!Projects\benchmark-models\runtime-mainline\build-cu12\bin\Release\llama-server.exe"
MODEL = r"D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/Qwen3.6-35B-A3B-MTP-UD-Q4_K_XL.gguf"
LOGDIR = r"D:\!Projects\benchmark-models\scripts"
OUT = os.path.join(LOGDIR, "b1_ncmoe_sweep_results.jsonl")
NCMOE_LIST = [int(x) for x in (sys.argv[1].split(",") if len(sys.argv) > 1 else ["20", "26", "32", "38", "44"])]
CTX = 32768
N_PREDICT = 256
RUNS = 2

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

def start_server(ncmoe):
    logf = open(os.path.join(LOGDIR, "b1_llama_ncmoe%d.log" % ncmoe), "w", encoding="utf-8")
    env = dict(os.environ)
    env["PATH"] = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;" + env.get("PATH", "")
    args = [SERVER, "-m", MODEL, "--alias", "local", "-ngl", "999", "-ncmoe", str(ncmoe),
            "-c", str(CTX), "-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on", "-t", "12",
            "-b", "2048", "-ub", "512",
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

def measure(tag):
    """TG: уникальный промпт, cache_prompt=false. Возвращает dict с t/s."""
    marker = "%s-%d" % (tag, int(time.time() * 1000))
    prompt = ("Составь подробный план поездки по Золотому кольцу России, маркер %s. "
              "Расскажи о городах, кухне и достопримечательностях." % marker)
    res = http("/completion", {"prompt": prompt, "n_predict": N_PREDICT,
                               "cache_prompt": False, "temperature": 0.7}, timeout=900)
    t = res.get("timings", {})
    return {"tag": tag, "pred_n": t.get("predicted_n"), "tg": round(t.get("predicted_per_second", 0), 2),
            "pp": round(t.get("prompt_per_second", 0), 2), "stop_type": res.get("stop_type"),
            "content_len": len(res.get("content", ""))}

def main():
    # lock clocks once
    subprocess.run(["nvidia-smi", "--lock-gpu-clocks=2800"], capture_output=True)
    print("clocks locked", flush=True)
    kill_server()
    for ncmoe in NCMOE_LIST:
        ok = start_server(ncmoe)
        if not ok:
            rec = {"ncmoe": ncmoe, "error": "server_not_ready"}
            print(json.dumps(rec, ensure_ascii=False), flush=True)
            open(OUT, "a", encoding="utf-8").write(json.dumps(rec) + "\n")
            continue
        time.sleep(10)  # стабилизация
        for i in range(RUNS):
            try:
                m = measure("ncmoe%d-run%d" % (ncmoe, i))
                m["ncmoe"] = ncmoe
                print(json.dumps(m, ensure_ascii=False), flush=True)
                open(OUT, "a", encoding="utf-8").write(json.dumps(m) + "\n")
            except Exception as e:
                print("measure error:", repr(e), flush=True)
        kill_server()
    print("SWEEP DONE", flush=True)

if __name__ == "__main__":
    main()
