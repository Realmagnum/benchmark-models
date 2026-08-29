# -*- coding: utf-8 -*-
"""B14: --load-mode none на 512k (TASKS B14).
Гипотеза: fit на 512k предупреждает «tensor overrides to CPU with mmap» —
переопределённые в RAM тензоры при mmap (default auto) остаются memory-mapped
и читаются страницами с диска; --load-mode none грузит их в RAM напрямую
(no mmap, no mlock) -> декод быстрее (меньше page-fault стalls).
Схема (как B13, ЕДИНСТВЕННОЕ отличие -- --load-mode none): --fit on --fit-ctx 262144,
-c 524288, -np 2, q4_0 KV, БЕЗ -ngl (правило fit!), MTP n-max 2 (лучший по B11),
БЕЗ mmproj (как B13). Глубокий префикс ~50k, уникальный маркер против LCP-кэша,
cache_prompt=false, locked 2800. Новый билд HEAD 50f068f.
Сравнение с B13 (default load-mode=auto/mmap): TG mean 43.1 (38.5/47.7), PP 1303,
VRAM 14.3 ГБ. Дополнительно фиксируется RAM (FreePhysicalMemory) до/после.
ВАЖНО: kill_server убивает ВСЕ llama-server, слушающие :8110 (в т.ч. зомби-дубли).
"""
import json, os, re, subprocess, time, urllib.request

PORT = 8110
BASE = "http://127.0.0.1:%d" % PORT
SERVER = r"D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12\bin\llama-server.exe"
MODEL = r"D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf"
LOGDIR = r"D:\!Projects\benchmark-models\scripts"
OUT = os.path.join(LOGDIR, "b14_loadmode_none_results.jsonl")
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

def free_ram_mb():
    try:
        out = subprocess.check_output(["wmic", "OS", "get", "FreePhysicalMemory", "/value"],
                                      text=True, errors="ignore")
        m = re.search(r"FreePhysicalMemory=(\d+)", out)
        return int(m.group(1)) // 1024 if m else -1
    except Exception:
        return -1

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
    logf = open(os.path.join(LOGDIR, "b14_llama_loadmode_none.log"), "w", encoding="utf-8")
    env = dict(os.environ)
    env["PATH"] = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;" + env.get("PATH", "")
    args = [SERVER, "-m", MODEL, "--alias", "local",
            "--fit", "on", "--fit-ctx", "262144",
            "-c", "524288", "-np", "2", "-ctk", "q4_0", "-ctv", "q4_0",
            "-fa", "on", "-t", "12", "-b", "2048", "-ub", "512",
            "--load-mode", "none",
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
    ram0 = free_ram_mb()
    marker = "B14_%d%d" % (os.getpid(), int(time.time()))
    reps = DEPTH // 10
    deep = (marker + ". " + "The quick brown fox jumps over the lazy dog. " * reps +
            "\n\nQuestion: Summarize the key points in Russian.")
    kill_server()
    time.sleep(3)
    ok = start_server()
    if not ok:
        rec = {"tag": "server_not_ready", "ram0_mb": ram0}
        print(json.dumps(rec, ensure_ascii=False), flush=True)
        open(OUT, "a", encoding="utf-8").write(json.dumps(rec) + "\n")
        return
    time.sleep(10)
    ram1 = free_ram_mb()
    open(OUT, "a", encoding="utf-8").write(json.dumps({"tag": "server_ready",
                                                       "ram0_mb": ram0, "ram1_mb": ram1}) + "\n")
    print("server ready, ram0=%d ram1=%d" % (ram0, ram1), flush=True)
    for i in range(RUNS):
        try:
            m = measure("loadmode_none-run%d" % i, deep)
            print(json.dumps(m, ensure_ascii=False), flush=True)
            open(OUT, "a", encoding="utf-8").write(json.dumps(m) + "\n")
        except Exception as e:
            print("measure error:", repr(e), flush=True)
            open(OUT, "a", encoding="utf-8").write(json.dumps({"tag": "run%d" % i, "error": repr(e)}) + "\n")
    print("B14 DONE", flush=True)

if __name__ == "__main__":
    main()
