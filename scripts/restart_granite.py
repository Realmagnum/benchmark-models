# -*- coding: utf-8 -*-
"""Перезапуск :8110 на granite-4.2-8b-G-Q5 (C12) с НОВЫМ билдом.
Dense 8B, G-Q5 mixed-квант. Smoke + замер d0 (test_speed.py).
"""
import os, subprocess, sys

SERVER = r"D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12\bin\llama-server.exe"
MODEL = r"D:/LMStudio/models/darioooooo0o/granite-4.2-8b-G-Q5-GGUF/granite-4.2-8b-G-Q5-Q5_K_M.gguf"
LOG = r"D:\!Projects\benchmark-models\scripts\llama_restart_granite.log"

env = dict(os.environ)
env["PATH"] = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;" + env.get("PATH", "")

args = [SERVER, "-m", MODEL, "--alias", "local", "-ngl", "999",
        "-c", "65536", "-np", "1", "-ctk", "q4_0", "-ctv", "q4_0", "-fa", "on", "-t", "12",
        "-b", "2048", "-ub", "512",
        "--host", "127.0.0.1", "--port", "8110"]

logf = open(LOG, "w", encoding="utf-8")
p = subprocess.Popen(args, stdout=logf, stderr=subprocess.STDOUT, env=env)
print("llama-server PID: %d" % p.pid, flush=True)
sys.stdout.flush()
p.wait()
print("llama-server exited rc=%d" % p.returncode, flush=True)
