#!/bin/bash
# Gemma-4-12B — BALANCED (36.2 t/s)
# Dense 12B, 6.3GB, works up to 131K context
/run/media/realmagnum/Data/Ubuntu/llama.cpp/build/bin/llama-server \
  -m /run/media/realmagnum/Data/Ubuntu/models/unsloth/gemma-4-12B-it-qat-GGUF/gemma-4-12B-it-qat-UD-Q4_K_XL.gguf \
  -ngl 99 -fa on -t 12 \
  -ctk q4_0 -ctv q4_0 \
  -b 2048 -ub 512 \
  --host 0.0.0.0 --port 11200
