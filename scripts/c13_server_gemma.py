# -*- coding: utf-8 -*-
"""Запуск тестового сервера :8110 для C13 (Gemma-4-12B-v2 Q6_K + MTP-драфт).
dense 12B -> full GPU (-ngl 999). Рантайм mainline (CUDA 12.8, MTP merged).
Драфт-модель MTP отдельным файлом (--model-draft). Перед замером - lock клоков.
Запуск: python scripts/c13_server_gemma.py [-c CTX] [-kv q4_0|q8_0] [-nmax N]
"""
import os, subprocess, sys, time

SERVER = r"D:\!Projects\benchmark-models\runtime-mainline\build-cu12\bin\Release\llama-server.exe"
MDIR   = r"D:/LMStudio/models/yuxinlu1/gemma-4-12B-agentic-fable5-composer2.5-v2-3.5x-tau2-GGUF"
MODEL  = MDIR + "/gemma4-v2-Q6_K.gguf"
DRAFT  = MDIR + "/gemma-4-12B-it-MTP-Q8_0.gguf"
LOG    = r"D:\!Projects\benchmark-models\scripts\llama_restart_08xx.log"
PORT   = 8110

def arg(v, name, default):
    return v[v.index(name)+1] if name in v else default

CTX  = int(arg(sys.argv, "-c", 65536))
KV   = arg(sys.argv, "-kv", "q4_0")
NMAX = int(arg(sys.argv, "-nmax", 3))

def kill_port(port):
    out = subprocess.check_output(["netstat", "-ano"], text=True, errors="ignore")
    pids = set()
    for line in out.splitlines():
        if ":%d " % port in line and "LISTENING" in line:
            pids.add(line.split()[-1])
    for pid in pids:
        subprocess.run(["taskkill", "/F", "/PID", pid], capture_output=True)
    if pids:
        time.sleep(5)

env = dict(os.environ)
env["PATH"] = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;" + env.get("PATH", "")

kill_port(PORT)

args = [SERVER, "-m", MODEL, "--model-draft", DRAFT,
        "--spec-type", "draft-mtp", "--spec-draft-n-min", "1", "--spec-draft-n-max", str(NMAX),
        "--alias", "local", "-ngl", "999", "-c", str(CTX),
        "-ctk", KV, "-ctv", KV, "-fa", "on", "-t", "12",
        "-b", "2048", "-ub", "512", "-np", "1",
        "--host", "127.0.0.1", "--port", str(PORT)]

logf = open(LOG, "w", encoding="utf-8")
p = subprocess.Popen(args, stdout=logf, stderr=subprocess.STDOUT, env=env)
print("llama-server PID: %d (ctx=%s kv=%s nmax=%s)" % (p.pid, CTX, KV, NMAX), flush=True)
sys.stdout.flush()
p.wait()
print("llama-server exited rc=%d" % p.returncode, flush=True)
