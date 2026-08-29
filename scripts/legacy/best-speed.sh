#!/bin/bash
# GigaChat3.1-10B — SPEED KING (173.9 t/s)
# MoE 1.8B active, 6.1GB, works at 65K+ context
/run/media/realmagnum/Data/Ubuntu/llama.cpp/build/bin/llama-server \
  -m /run/media/realmagnum/Data/Ubuntu/models/ai-sage/GigaChat3.1-10B-A1.8B-GGUF/GigaChat3.1-10B-A1.8B-q4_K_M.gguf \
  -ngl 99 -fa on -t 12 \
  -ctk q4_0 -ctv q4_0 \
  -b 2048 -ub 512 \
  --host 0.0.0.0 --port 11200
