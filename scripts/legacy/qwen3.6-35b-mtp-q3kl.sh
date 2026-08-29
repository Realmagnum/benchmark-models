#!/bin/bash
# Qwen3.6-35B-A3B MTP Q3_K_XL — speculative + fit
# --fit on handles GPU/CPU split for 16GB VRAM
/run/media/realmagnum/Data/Ubuntu/llama.cpp/build/bin/llama-server \
  -m "/run/media/realmagnum/Data/Ubuntu/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/Qwen3.6-35B-A3B-MTP-UD-Q3_K_XL.gguf" \
  --mmproj "/run/media/realmagnum/Data/Ubuntu/models/unsloth/Qwen3.6-35B-A3B-GGUF/mmproj-Qwen3.6-35B-A3B-BF16.gguf" \
  -fa on -t 12 \
  -ctk q4_0 -ctv q4_0 \
  -b 4096 -ub 512 \
  --parallel 1 \
  --fit on --fit-ctx 262144 \
  --spec-type draft-mtp --spec-draft-n-max 3 \
  --host 0.0.0.0 --port 11200
