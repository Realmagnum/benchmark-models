# -*- coding: utf-8 -*-
"""Перезапуск базового сервера :8110 (конфиг из LOG-autonomous.md «Состояние на старт»):
Qwen3.6-35B-A3B-UD-Q2_K_XL full GPU (-ngl 999) / 256k / q8_0 KV / MTP n3 / mmproj.
НОВЫЙ билд llama.cpp HEAD 50f068f (src-llama, nvcc 12.8, sm_89).
"""
import os, subprocess, sys, time

SERVER = r"D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12\bin\llama-server.exe"
MODEL = r"D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf"
MMPROJ = r"D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/mmproj-F32.gguf"
LOG = r"D:\!Projects\benchmark-models\scripts\llama_restart_08xx.log"
PORT = 8110

def kill_port(port):
    """ГРАБЛИ №17: убить ВСЕ процессы, слушающие порт (SO_REUSEADDR позволяет
    двойной бинд -> иначе остаётся зомби-сервер, перехватывающий/делящий порт)."""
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

args = [SERVER, "-m", MODEL, "--mmproj", MMPROJ, "--alias", "local", "-ngl", "999",
        "-c", "262144", "-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on", "-t", "12",
        "-b", "2048", "-ub", "512",
        "--spec-type", "draft-mtp", "--spec-draft-n-min", "1", "--spec-draft-n-max", "3",
        "--chat-template-kwargs", '{"enable_thinking":false}',
        "--host", "127.0.0.1", "--port", "8110"]

logf = open(LOG, "w", encoding="utf-8")
p = subprocess.Popen(args, stdout=logf, stderr=subprocess.STDOUT, env=env)
print("llama-server PID: %d" % p.pid, flush=True)
sys.stdout.flush()
p.wait()
print("llama-server exited rc=%d" % p.returncode, flush=True)
