# -*- coding: utf-8 -*-
"""C13: свип spec-draft-n-max на КОРОТКОМ ctx (KV q4_0), locked clock, gemma-4-12B-v2 Q6_K + MTP-драфт.
Восстановление сторожа (watchdog 2026-09-08 01:xx): оригинальный свип на 262k крашил сервер
(GGML_ASSERT n_outputs_max <= cparams.n_outputs_max, llama-context.cpp:2189, build 34af94c —
после ~2-3 запросов, на любом nmax). На 64k сервер стабилен. "off" = БЕЗ драфт-модели
(честный dense baseline; конфиг nmax=0 С загруженным драфтом и n-min=1 крашит сервер на 1-м запросе).
gen() с retry: кратковременный ConnectionReset (дроп задачи) сервер переживает.
Запуск: python scripts/c13_sweep_nmax.py [NREP=3] [CTX=65536]
Результат: scripts/c13_nmax_sweep_results.jsonl
"""
import os, sys, json, time, subprocess, urllib.request

SERVER = r"D:\!Projects\benchmark-models\runtime-mainline\build-cu12\bin\Release\llama-server.exe"
MDIR   = r"D:/LMStudio/models/yuxinlu1/gemma-4-12B-agentic-fable5-composer2.5-v2-3.5x-tau2-GGUF"
MODEL  = MDIR + "/gemma4-v2-Q6_K.gguf"
DRAFT  = MDIR + "/gemma-4-12B-it-MTP-Q8_0.gguf"
PORT   = 8110
NREP   = int(sys.argv[1]) if len(sys.argv) > 1 else 3
CTX    = int(sys.argv[2]) if len(sys.argv) > 2 else 65536
KV     = "q4_0"
NP     = 200
CONFIGS = [("off", None), ("n2", 2), ("n3", 3), ("n4", 4), ("n5", 5)]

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

def build_args(nmax):
    args = [SERVER, "-m", MODEL, "--alias", "local", "-ngl", "999", "-c", str(CTX),
            "-ctk", KV, "-ctv", KV, "-fa", "on", "-t", "12",
            "-b", "2048", "-ub", "512", "-np", "1",
            "--host", "127.0.0.1", "--port", str(PORT)]
    if nmax is not None:
        args += ["--model-draft", DRAFT, "--spec-type", "draft-mtp",
                 "--spec-draft-n-min", "1", "--spec-draft-n-max", str(nmax)]
    return args

def start_server(nmax, logname):
    kill_port(PORT)
    logf = open(r"D:\!Projects\benchmark-models\scripts\c13_sweep_%s.log" % logname, "w", encoding="utf-8")
    proc = subprocess.Popen(build_args(nmax), stdout=logf, stderr=subprocess.STDOUT, env=env)
    ok = wait_health()
    return proc, logf, ok

def wait_health(timeout=180):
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

env = dict(os.environ)
env["PATH"] = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;" + env.get("PATH", "")

results = []
for name, nmax in CONFIGS:
    proc, logf, ok = start_server(nmax, name)
    if not ok:
        print(name, "FAILED to start", flush=True)
        try: proc.kill()
        except Exception: pass
        logf.close()
        results.append({"nmax": nmax, "name": name, "error": "server_start_failed"})
        continue
    vram = None
    try:
        vram = subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader"],
                                       text=True).strip().split()[0]
    except Exception:
        pass
    pps_list, errs = [], []
    for i in range(NREP):
        for attempt in range(2):  # retry on transient drop / restart on crash
            try:
                dt, pn, pps = gen(PROMPTS[i % len(PROMPTS)])
                pps_list.append(round(pps, 2))
                errs.append(None)
                break
            except Exception as e:
                alive = proc.poll() is None
                errs.append("%s(alive=%s)" % (type(e).__name__, alive))
                if not alive:
                    proc, logf, ok = start_server(nmax, name)  # restart, reuse logfile
                    if not ok:
                        errs[-1] += " restart_failed"
                        break
                    time.sleep(2)
                else:
                    time.sleep(3)
        time.sleep(1)
    if pps_list:
        mean = round(sum(pps_list)/len(pps_list), 2)
    else:
        mean = None
    results.append({"nmax": nmax, "name": name, "ctx": CTX, "vram_mib": vram,
                    "pps_list": pps_list, "pps_mean": mean, "errors": errs})
    print("%-4s vram=%-7s pps=%s mean=%s errs=%s" % (name, vram, pps_list, mean, errs), flush=True)
    try:
        proc.terminate()
        time.sleep(2)
        proc.kill()
    except Exception:
        pass
    logf.close()

with open(r"D:\!Projects\benchmark-models\scripts\c13_nmax_sweep_results.jsonl", "w", encoding="utf-8") as f:
    for r in results:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print("DONE")
