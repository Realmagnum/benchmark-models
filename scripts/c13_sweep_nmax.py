# -*- coding: utf-8 -*-
"""C13: свип spec-draft-n-max на 262k ctx (KV q4_0), locked clock, dense gemma-4-12B-v2 Q6_K + MTP-драфт.
Для каждого nmax: рестарт сервера, N генераций (короткий промпт), средний pps. nmax=0 => MTP off (baseline).
Проверка, что MTP реально активен (off vs on), и поиск оптимума. Результат в stdout + jsonl.
"""
import os, sys, json, time, subprocess, urllib.request

SERVER = r"D:\!Projects\benchmark-models\runtime-mainline\build-cu12\bin\Release\llama-server.exe"
MDIR   = r"D:/LMStudio/models/yuxinlu1/gemma-4-12B-agentic-fable5-composer2.5-v2-3.5x-tau2-GGUF"
MODEL  = MDIR + "/gemma4-v2-Q6_K.gguf"
DRAFT  = MDIR + "/gemma-4-12B-it-MTP-Q8_0.gguf"
PORT   = 8110
CTX    = 262144
KV     = "q4_0"
NREP   = int(sys.argv[1]) if len(sys.argv) > 1 else 3
NP     = 220  # n_predict per gen
CONFIGS = [("off",0), ("n2",2), ("n3",3), ("n4",4), ("n5",5)]

PROMPTS = [
    "Write a Python function to compute the nth Fibonacci number and explain it.\n",
    "Explain in detail how TCP three-way handshake works.\n",
    "Write a regex to validate IPv4 addresses in Python.\n",
]

def kill_port(port):
    out = subprocess.check_output(["netstat", "-ano"], text=True, errors="ignore")
    pids = set()
    for line in out.splitlines():
        if ":%d " % port in line and "LISTENING" in line:
            pids.add(line.split()[-1])
    for pid in pids:
        subprocess.run(["taskkill", "/F", "/PID", pid], capture_output=True)
    time.sleep(4)

def gen(prompt):
    body = json.dumps({"prompt": prompt, "n_predict": NP, "temperature": 0,
                       "seed": 7, "cache_prompt": False}).encode()
    req = urllib.request.Request("http://127.0.0.1:%d/completion" % PORT, body,
                                 {"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=240) as r:
        out = json.load(r)
    dt = time.time() - t0
    n = out.get("timings", {})
    return dt, n.get("predicted_n"), n.get("predicted_per_second")

def wait_health(timeout=150):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/health" % PORT, timeout=3) as r:
                if json.load(r).get("status") == "ok":
                    return True
        except Exception:
            pass
        time.sleep(3)
    return False

env = dict(os.environ)
env["PATH"] = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;" + env.get("PATH", "")

results = []
for name, nmax in CONFIGS:
    kill_port(PORT)
    args = [SERVER, "-m", MODEL, "--model-draft", DRAFT,
            "--spec-type", "draft-mtp", "--spec-draft-n-min", "1", "--spec-draft-n-max", str(nmax),
            "--alias", "local", "-ngl", "999", "-c", str(CTX),
            "-ctk", KV, "-ctv", KV, "-fa", "on", "-t", "12",
            "-b", "2048", "-ub", "512", "-np", "1",
            "--host", "127.0.0.1", "--port", str(PORT)]
    logf = open(r"D:\!Projects\benchmark-models\scripts\c13_sweep_%s.log" % name, "w", encoding="utf-8")
    proc = subprocess.Popen(args, stdout=logf, stderr=subprocess.STDOUT, env=env)
    ok = wait_health()
    if not ok:
        print(name, "FAILED to start", flush=True)
        proc.kill(); continue
    vram = None
    try:
        vram = subprocess.check_output(["nvidia-smi","--query-gpu=memory.used","--format=csv,noheader"],
                                       text=True).strip().split()[0]
    except Exception: pass
    pps_list = []
    for i in range(NREP):
        dt, pn, pps = gen(PROMPTS[i % len(PROMPTS)])
        pps_list.append(round(pps, 2))
        time.sleep(1)
    mean = round(sum(pps_list)/len(pps_list), 2)
    results.append({"nmax": nmax, "name": name, "vram_mib": vram,
                    "pps_list": pps_list, "pps_mean": mean})
    print("%-4s vram=%-6s pps=%s mean=%s" % (name, vram, pps_list, mean), flush=True)
    proc.terminate()
    time.sleep(3)
    proc.kill()
    logf.close()

with open(r"D:\!Projects\benchmark-models\scripts\c13_nmax_sweep_results.jsonl", "w", encoding="utf-8") as f:
    for r in results:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print("DONE")
