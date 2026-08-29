#!/bin/bash
# Qwen3.6-35B-A3B Q4_K_M — optimized (n-cpu-moe=16, 65.7 t/s)
LLAMA_SERVER="/run/media/realmagnum/Data/Ubuntu/llama.cpp/build/bin/llama-server"
MODEL="/run/media/realmagnum/Data/Ubuntu/models/lmstudio-community/Qwen3.6-35B-A3B-GGUF/Qwen3.6-35B-A3B-Q4_K_M.gguf"
MMPROJ="/run/media/realmagnum/Data/Ubuntu/models/lmstudio-community/Qwen3.6-35B-A3B-GGUF/mmproj-Qwen3.6-35B-A3B-BF16.gguf"

echo "Starting Qwen3.6-35B-A3B-Q4_K_M (n-cpu-moe=16)..."
$LLAMA_SERVER \
  -m "$MODEL" \
  --mmproj "$MMPROJ" \
  -ngl 99 \
  -c 131072 \
  -fa on \
  -ctk q4_0 -ctv q4_0 \
  --n-cpu-moe 16 \
  --temp 0.7 --top-p 0.95 --top-k 20 --min-p 0.0 \
  --batch-size 2048 --ubatch-size 512 \
  --parallel 1 \
  --host 0.0.0.0 --port 11200
