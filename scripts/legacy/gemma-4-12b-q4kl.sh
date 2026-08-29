#!/bin/bash
# Gemma-4-12B-it-qat Q4_K_XL — fit mode + speculative
# --fit on handles GPU/CPU split automatically
/run/media/realmagnum/Data/Ubuntu/llama.cpp/build/bin/llama-server \
  -m "/run/media/realmagnum/Data/Ubuntu/models/unsloth/gemma-4-12B-it-qat-GGUF/gemma-4-12B-it-qat-UD-Q4_K_XL.gguf" \
  --model-draft "/run/media/realmagnum/Data/Ubuntu/models/unsloth/gemma-4-12B-it-qat-GGUF/gemma-4-12B-it-F16-MTP.gguf" \
  -fa on -t 12 \
  -ctk q4_0 -ctv q4_0 \
  -b 4096 -ub 512 \
  --parallel 2 \
  --fit on --fit-ctx 262144 \
  --spec-type draft-mtp --spec-draft-n-max 3 \
  --temp 0.7 --top-p 0.95 --top-k 20 \
  --host 0.0.0.0 --port 11200
