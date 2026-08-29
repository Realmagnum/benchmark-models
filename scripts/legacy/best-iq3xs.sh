#!/bin/bash
# Ornith-1.0-35B IQ3_XS — FIT ON MODE
# --fit on auto-adjusts GPU/CPU split for 16GB VRAM
# 2 parallel slots × 131K context each
/run/media/realmagnum/Data/Ubuntu/llama.cpp/build/bin/llama-server \
  -m /run/media/realmagnum/Data/Ubuntu/models/bartowski/Ornith-1.0-35B-GGUF/deepreinforce-ai_Ornith-1.0-35B-IQ3_XS.gguf \
  -fa on -t 12 \
  -ctk q4_0 -ctv q4_0 \
  -b 4096 -ub 1024 \
  --parallel 2 \
  --fit on --fit-ctx 262144 \
  --host 0.0.0.0 --port 11200
