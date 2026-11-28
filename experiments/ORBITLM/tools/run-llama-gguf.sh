#!/bin/bash
# llama.cpp server for OrbitLM GGUF quants with quantized KV cache.
# usage: run-llama-gguf.sh MODEL CTX KVK KVV PORT
MODEL=$1; CTX=${2:-32768}; KVK=${3:-q8_0}; KVV=${4:-q8_0}; PORT=${5:-18080}
C=/root/cuda-libs/nvidia/cu13
export LD_LIBRARY_PATH="$C/lib:${LD_LIBRARY_PATH:-}"
exec /root/llama-ouro/build/bin/llama-server \
  -m "$MODEL" -c "$CTX" -ctk "$KVK" -ctv "$KVV" \
  -ngl 99 -np 1 -fa on --host 127.0.0.1 --port "$PORT" --alias orbitlm
