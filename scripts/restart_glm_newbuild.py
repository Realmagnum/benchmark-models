# -*- coding: utf-8 -*-
"""Перезапуск :8110 на GLM-4.7-Flash UD-Q3_K_XL с НОВЫМ билдом llama.cpp
(HEAD 50f068f, nvcc 12.8, sm_89) для ретеста MLA-фикса (issue #19081).
Конфиг воспроизводит glm_flash_test.log: 1 слот, 131072 ctx, thinking off.
Паттерн Popen-args как в restart_baseline.py (обходит quoting-грабли git-bash).
"""
import os, subprocess, sys

SERVER = r"D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12\bin\llama-server.exe"
MODEL = r"D:/LMStudio/models/unsloth/GLM-4.7-Flash-GGUF/GLM-4.7-Flash-UD-Q3_K_XL.gguf"
LOG = r"D:\!Projects\benchmark-models\scripts\llama_restart_glm_newbuild.log"

env = dict(os.environ)
env["PATH"] = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;" + env.get("PATH", "")

args = [SERVER, "-m", MODEL, "--alias", "local", "-ngl", "999",
        "-c", "131072", "-np", "1", "-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on", "-t", "12",
        "-b", "2048", "-ub", "512",
        "--chat-template-kwargs", '{"enable_thinking":false}',
        "--host", "127.0.0.1", "--port", "8110"]

logf = open(LOG, "w", encoding="utf-8")
p = subprocess.Popen(args, stdout=logf, stderr=subprocess.STDOUT, env=env)
print("llama-server PID: %d" % p.pid, flush=True)
sys.stdout.flush()
p.wait()
print("llama-server exited rc=%d" % p.returncode, flush=True)
