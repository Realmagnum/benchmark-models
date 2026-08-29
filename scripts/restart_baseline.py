# -*- coding: utf-8 -*-
"""Перезапуск базового сервера :8110 (конфиг из LOG-autonomous.md «Состояние на старт»):
Qwen3.6-35B-A3B-UD-Q2_K_XL full GPU (-ngl 999) / 256k / q8_0 KV / MTP n3 / mmproj.
Тот же паттерн Popen-args, что в b1_ncmoe_sweep.py (обходит quoting-грабли git-bash).
Процесс держится, пока жив llama-server (p.wait()).
"""
import os, subprocess, sys

SERVER = r"D:\!Projects\benchmark-models\runtime-mainline\build-cu12\bin\Release\llama-server.exe"
MODEL = r"D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf"
MMPROJ = r"D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/mmproj-F32.gguf"
LOG = r"D:\!Projects\benchmark-models\scripts\llama_restart_08xx.log"

env = dict(os.environ)
env["PATH"] = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;" + env.get("PATH", "")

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
