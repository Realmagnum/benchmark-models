#!/bin/bash
# Qwopus3.6-27B-v2 MTP Q3_K_M — fit mode
/run/media/realmagnum/Data/Ubuntu/llama.cpp/build/bin/llama-server \
  -m "/run/media/realmagnum/Data/Ubuntu/models/Jackrong/Qwopus3.6-27B-v2-MTP-GGUF/Qwopus3.6-27B-v2-MTP-Q3_K_M.gguf" \
  --mmproj "/run/media/realmagnum/Data/Ubuntu/models/unsloth/Qwen3.6-35B-A3B-GGUF/mmproj-Qwen3.6-35B-A3B-BF16.gguf" \
  -fa on -t 12 \
  -ctk q4_0 -ctv q4_0 \
  -b 2048 -ub 256 \
  --parallel 1 \
  --fit on --fit-ctx 65536 \
  --spec-type draft-mtp --spec-draft-n-max 3 \
  --host 0.0.0.0 --port 11200
