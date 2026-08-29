#!/bin/bash
# Qwen3.6-35B Q3_K_XL — BIG BRAIN (41.9 t/s)
# 35B MoE (3B active), partial GPU offload, best quality
/run/media/realmagnum/Data/Ubuntu/llama.cpp/build/bin/llama-server \
  -m /run/media/realmagnum/Data/Ubuntu/models/unsloth/Qwen3.6-35B-A3B-GGUF/Qwen3.6-35B-A3B-UD-Q3_K_XL.gguf \
  -ngl 30 -fa on -t 12 \
  -ctk q4_0 -ctv q4_0 \
  -b 2048 -ub 512 \
  --host 0.0.0.0 --port 11200
