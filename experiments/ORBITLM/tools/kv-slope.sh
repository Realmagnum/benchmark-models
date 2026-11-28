#!/bin/bash
# Measure KV bytes/token and the VRAM-limited max context for a GGUF + KV type.
# usage: kv-slope.sh MODEL LABEL KVK KVV
set -uo pipefail
MODEL=$1; LABEL=$2; KVK=${3:-q8_0}; KVV=${4:-q8_0}
C=/root/cuda-libs/nvidia/cu13
export LD_LIBRARY_PATH="$C/lib:${LD_LIBRARY_PATH:-}"
BIN=/root/llama-ouro/build/bin
PORT=19610

measure() {
  local ctx=$1
  pkill -f "llama-server" 2>/dev/null
  sleep 3
  nohup $BIN/llama-server -m "$MODEL" -c "$ctx" -ctk "$KVK" -ctv "$KVV" \
    -ngl 99 -np 1 -fa on --host 127.0.0.1 --port "$PORT" --alias orbitlm > "/root/kvprobe-$LABEL-$ctx.log" 2>&1 &
  for i in $(seq 1 120); do
    sleep 3
    code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 3 "http://127.0.0.1:$PORT/health")
    [ "$code" = "200" ] && break
  done
  used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | tr -d ' ')
  echo "$LABEL ctx=$ctx health=$code vram_mib=$used kv=$KVK/$KVV"
  pkill -f "llama-server"
  sleep 3
}

measure 8192
measure 32768
