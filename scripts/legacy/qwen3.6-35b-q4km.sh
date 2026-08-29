#!/bin/bash
# Qwen3.6-35B-A3B Q4_K_M — n-cpu-moe=16 (65.7 t/s)
# Offload only MoE experts to CPU, keep attention/FFN on GPU
/run/media/realmagnum/Data/Ubuntu/llama.cpp/build/bin/llama-server \
  -m "/run/media/realmagnum/Data/Ubuntu/models/lmstudio-community/Qwen3.6-35B-A3B-GGUF/Qwen3.6-35B-A3B-Q4_K_M.gguf" \
  --mmproj "/run/media/realmagnum/Data/Ubuntu/models/lmstudio-community/Qwen3.6-35B-A3B-GGUF/mmproj-Qwen3.6-35B-A3B-BF16.gguf" \
  -ngl 99 -fa on -t 12 \
  -ctk q4_0 -ctv q4_0 \
  -b 2048 -ub 512 \
  --n-cpu-moe 16 \
  --parallel 1 \
  --host 0.0.0.0 --port 11200
