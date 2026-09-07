# -*- coding: utf-8 -*-
"""C13: проб стабильности заданного билда на большом ctx: N последовательных генераций,
сервер должен пережить без GGML_ASSERT. Арг: python c13_probe_build.py <server> <ctx> <nmax> <N>
Вывод построчно: pps/краш. off (nmax<=0) = без драфта.
"""
import os, sys, json, time, subprocess, urllib.request

SERVER = sys.argv[1]
CTX    = int(sys.argv[2])
NMAX   = int(sys.argv[3])
NGEN   = int(sys.argv[4]) if len(sys.argv) > 4 else 6
MDIR   = r"D:/LMStudio/models/yuxinlu1/gemma-4-12B-agentic-fable5-composer2.5-v2-3.5x-tau2-GGUF"
MODEL  = MDIR + "/gemma4-v2-Q6_K.gguf"
DRAFT  = MDIR + "/gemma-4-12B-it-MTP-Q8_0.gguf"
PORT   = 8110
KV     = "q4_0"
NP     = 200
PROMPTS = [
    "Write a Python function to compute the nth Fibonacci number and explain it.\n",
    "Explain in detail how TCP three-way handshake works.\n",
    "Write a regex to validate IPv4 addresses in Python.\n",
    "Describe the main data structures in Python and their use cases.\n",
    "Write a function to reverse a linked list in place.\n",
    "Explain what a semaphore is and give a code example.\n",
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

def wait_health(timeout=240):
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
    n = out.get("timings", {})
    return time.time() - t0, n.get("predicted_n"), n.get("predicted_per_second")

env = dict(os.environ)
env["PATH"] = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;" + env.get("PATH", "")

kill_port(PORT)
args = [SERVER, "-m", MODEL, "--alias", "local", "-ngl", "999", "-c", str(CTX),
        "-ctk", KV, "-ctv", KV, "-fa", "on", "-t", "12",
        "-b", "2048", "-ub", "512", "-np", "1",
        "--host", "127.0.0.1", "--port", str(PORT)]
if NMAX > 0:
    args[1:1] = ["--model-draft", DRAFT, "--spec-type", "draft-mtp",
                 "--spec-draft-n-min", "1", "--spec-draft-n-max", str(NMAX)]

print("server=%s ctx=%s nmax=%s" % (os.path.basename(SERVER), CTX, NMAX), flush=True)
if not wait_health():
    print("SERVER FAILED TO START", flush=True); sys.exit(1)
print("started, VRAM:",
      subprocess.check_output(["nvidia-smi","--query-gpu=memory.used","--format=csv,noheader"], text=True).strip(), flush=True)

alive = True
for i in range(NGEN):
    try:
        dt, pn, pps = gen(PROMPTS[i % len(PROMPTS)])
        print("gen%02d pps=%.2f pn=%s wall=%.1fs" % (i+1, pps, pn, dt), flush=True)
    except Exception as e:
        alive = subprocess.check_call(["tasklist","/FI","IMAGENAME eq llama-server.exe"], stdout=subprocess.DEVNULL) == 0
        # tasklist exit 1 when not found; detect process liveness via port
        import socket
        s = socket.socket(); s.settimeout(1)
        conn = s.connect_ex(("127.0.0.1", PORT)) == 0
        s.close()
        print("gen%02d FAILED %s (port_alive=%s)" % (i+1, type(e).__name__, conn), flush=True)
        if not conn:
            print("SERVER DIED at gen %d -> CRASH" % (i+1), flush=True)
            break
    time.sleep(1)

print("PROBE END (survived %d gens)" % (i+1), flush=True)
