# -*- coding: utf-8 -*-
"""C13 probe: dense-only (NO draft) stability + TG, или MTP-on при --draft.
Запуск: python scripts/c13_probe_nodraft.py [CTX] [NREP] [--draft [NMAX]]
Проверка гипотезы: краши GGML_ASSERT n_outputs_max зависят от ctx; MTP off vs on TG.
"""
import os, sys, json, time, subprocess, urllib.request

SERVER = r"D:\!Projects\benchmark-models\runtime-mainline\build-cu12\bin\Release\llama-server.exe"
MDIR   = r"D:/LMStudio/models/yuxinlu1/gemma-4-12B-agentic-fable5-composer2.5-v2-3.5x-tau2-GGUF"
MODEL  = MDIR + "/gemma4-v2-Q6_K.gguf"
DRAFT  = MDIR + "/gemma-4-12B-it-MTP-Q8_0.gguf"
LOG    = r"D:\!Projects\benchmark-models\scripts\llama_restart_08xx.log"
PORT   = 8110
DRAFT_ON = "--draft" in sys.argv
if DRAFT_ON:
    _idx = sys.argv.index("--draft")
    NMAX = int(sys.argv[_idx+1]) if len(sys.argv) > _idx+1 and sys.argv[_idx+1].isdigit() else 3
else:
    NMAX = None
NREP   = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 3
CTX    = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 262144
NP     = 200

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

kill_port(PORT)
args = [SERVER, "-m", MODEL, "--alias", "local", "-ngl", "999", "-c", str(CTX),
        "-ctk", "q4_0", "-ctv", "q4_0", "-fa", "on", "-t", "12",
        "-b", "2048", "-ub", "512", "-np", "1",
        "--host", "127.0.0.1", "--port", str(PORT)]
if DRAFT_ON:
    args += ["--model-draft", DRAFT, "--spec-type", "draft-mtp",
             "--spec-draft-n-min", "1", "--spec-draft-n-max", str(NMAX)]
print("mode=%s ctx=%s nmax=%s" % ("MTP-on" if DRAFT_ON else "dense", CTX, NMAX), flush=True)
logf = open(LOG, "w", encoding="utf-8")
proc = subprocess.Popen(args, stdout=logf, stderr=subprocess.STDOUT, env=env)
print("no-draft llama-server PID: %d" % proc.pid, flush=True)
ok = wait_health()
if not ok:
    print("FAILED to start (no health in 150s)", flush=True)
    proc.kill()
    sys.exit(1)
print("health OK", flush=True)
for i in range(NREP):
    try:
        dt, pn, pps = gen(PROMPTS[i % len(PROMPTS)])
        print("run%d pred_n=%s tg=%.2f wall=%.1fs" % (i, pn, pps, dt), flush=True)
    except Exception as e:
        print("run%d EXCEPTION: %r" % (i, e), flush=True)
        alive = proc.poll() is None
        print("  server_alive_after=%s" % alive, flush=True)
        if not alive:
            break
    time.sleep(2)
alive = proc.poll() is None
print("server_alive_final=%s rc=%s" % (alive, proc.poll()), flush=True)
try:
    vram = subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used",
                                    "--format=csv,noheader"], text=True).strip()
    print("vram_mib=%s" % vram.split()[0], flush=True)
except Exception:
    pass
