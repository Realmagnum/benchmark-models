# -*- coding: utf-8 -*-
"""D6 v3: TG-замер mmap vs --load-mode none на baseline (full GPU), 3 прогона x 128 ток."""
import json, os, subprocess, sys, time, urllib.request

SERVER = r"D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12\bin\llama-server.exe"
MODEL = r"D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf"
MMPROJ = r"D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/mmproj-F32.gguf"
LOG_NONE = r"D:\!Projects\benchmark-models\downloads\d6_nommap_server.log"
LOG_BASE = r"D:\!Projects\benchmark-models\scripts\llama_restart_08xx.log"
PORT = 8110
PROMPT = "Перечисли 20 крупнейших городов России с населением более миллиона жителей."
BASE_ARGS = ["-m", MODEL, "--mmproj", MMPROJ, "--alias", "local", "-ngl", "999",
             "-c", "262144", "-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on", "-t", "12",
             "-b", "2048", "-ub", "512",
             "--spec-type", "draft-mtp", "--spec-draft-n-min", "1", "--spec-draft-n-max", "3",
             "--chat-template-kwargs", '{"enable_thinking":false}',
             "--host", "127.0.0.1", "--port", "8110"]


def kill_port(port):
    out = subprocess.check_output(["netstat", "-ano"], text=True, errors="ignore")
    pids = set()
    for line in out.splitlines():
        if ":%d " % port in line and "LISTENING" in line:
            pids.add(line.split()[-1])
    for pid in pids:
        subprocess.run(["taskkill", "/F", "/PID", pid], capture_output=True)
    if pids:
        time.sleep(6)


def health():
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/health" % PORT, timeout=4) as r:
            return r.status == 200
    except Exception:
        return False


def vram_mib():
    out = subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used",
                                   "--format=csv,noheader,nounits"], text=True)
    return float(out.strip().split(",")[0])


def start(extra_args, logpath):
    kill_port(PORT)
    env = dict(os.environ)
    env["PATH"] = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;" + env.get("PATH", "")
    args = [SERVER] + BASE_ARGS + extra_args
    logf = open(logpath, "w", encoding="utf-8")
    p = subprocess.Popen(args, stdout=logf, stderr=subprocess.STDOUT, env=env)
    t0 = time.time()
    while time.time() - t0 < 180:
        if health():
            time.sleep(5)
            return p.pid
        time.sleep(3)
    return p.pid


def bench(tag, runs=3, max_tokens=128):
    tgs = []
    preds = []
    for i in range(runs):
        body = json.dumps({"messages": [{"role": "user", "content": PROMPT}],
                           "max_tokens": max_tokens, "temperature": 0.7}).encode("utf-8")
        req = urllib.request.Request("http://127.0.0.1:%d/v1/chat/completions" % PORT, body,
                                     {"Content-Type": "application/json"})
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=300) as r:
            j = json.loads(r.read().decode("utf-8"))
        wall = time.time() - t0
        u = j["usage"]
        gen = u.get("completion_tokens", 0)
        tg = u.get("timings", {}).get("predicted_per_second", 0)
        pred = u.get("timings", {}).get("predicted_n", 0)
        tgs.append(round(tg, 1) if tg else round(gen / wall, 1))
        preds.append(pred)
        time.sleep(2)
    mean = sum(tgs) / len(tgs)
    print("%s: TG %s -> mean %.1f t/s, pred_n %s" % (tag, tgs, mean, preds), flush=True)
    return {"tag": tag, "tg_runs": tgs, "tg_mean": round(mean, 1), "pred_n": preds}


def main():
    res = []
    pid_mmap = int(sys.argv[1])
    print("STEP1 mmap: pid=%d" % pid_mmap, flush=True)
    res.append(bench("mmap"))

    print("STEP2 load-mode none", flush=True)
    pid_none = start(["--load-mode", "none"], LOG_NONE)
    print("  started pid=%d" % pid_none, flush=True)
    res.append(bench("load-mode-none"))

    print("STEP3 restore baseline", flush=True)
    pid_base = start([], LOG_BASE)
    print("  started pid=%d" % pid_base, flush=True)
    res.append(bench("restored-mmap"))

    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
