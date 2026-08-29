#!/bin/bash
# Qwen3.6-35B-A3B Q4_K_M — speed test (fit mode)
/run/media/realmagnum/Data/Ubuntu/llama.cpp/build/bin/llama-server \
  -m "/run/media/realmagnum/Data/Ubuntu/models/lmstudio-community/Qwen3.6-35B-A3B-GGUF/Qwen3.6-35B-A3B-Q4_K_M.gguf" \
  --mmproj "/run/media/realmagnum/Data/Ubuntu/models/lmstudio-community/Qwen3.6-35B-A3B-GGUF/mmproj-Qwen3.6-35B-A3B-BF16.gguf" \
  -fa on -t 12 \
  -ctk q4_0 -ctv q4_0 \
  -b 4096 -ub 1024 \
  --parallel 2 \
  --fit on --fit-ctx 262144 \
  --host 0.0.0.0 --port 11200
