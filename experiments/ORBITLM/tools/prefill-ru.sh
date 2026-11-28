#!/bin/bash
# Prefill re-measure for GGUF (cache-safe) + Russian quality probe on three variants.
set -uo pipefail
C=/root/cuda-libs/nvidia/cu13
export LD_LIBRARY_PATH="$C/lib:${LD_LIBRARY_PATH:-}"
BIN=/root/llama-ouro/build/bin
LAD=/mnt/d/!Projects/llama-swap/profiles/ladder-orbitlm.py
RU=/mnt/d/!Projects/llama-swap/profiles/ru-quality.py

wait_health() {
  local port=$1
  for i in $(seq 1 120); do
    sleep 4
    code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 4 "http://127.0.0.1:$port/health")
    [ "$code" = "200" ] && { echo 200; return; }
  done
  echo "$code"
}

prefill_gguf() {
  local M=$1 L=$2 KVK=$3 KVV=$4
  pkill -f llama-server 2>/dev/null; sleep 3
  nohup $BIN/llama-server -m "$M" -c 32768 -ctk "$KVK" -ctv "$KVV" -ngl 99 -np 1 -fa on \
    --host 127.0.0.1 --port 19950 --alias orbitlm > "/root/ladder-$L.log" 2>&1 &
  local h; h=$(wait_health 19950)
  echo "=== prefill $L health=$h ==="
  [ "$h" = "200" ] && /root/venvs/orbitlm/bin/python "$LAD" http://127.0.0.1:19950 orbitlm 8000,16000,24000,30000 2>&1 | grep -v Warning
  pkill -f llama-server; sleep 3
}

ru_gguf() {
  local M=$1 L=$2 KVK=$3 KVV=$4
  pkill -f llama-server 2>/dev/null; sleep 3
  nohup $BIN/llama-server -m "$M" -c 32768 -ctk "$KVK" -ctv "$KVV" -ngl 99 -np 1 -fa on \
    --host 127.0.0.1 --port 19970 --alias orbitlm > "/root/ru-$L.log" 2>&1 &
  local h; h=$(wait_health 19970)
  echo "=== ru $L health=$h ==="
  [ "$h" = "200" ] && /root/venvs/orbitlm/bin/python "$RU" http://127.0.0.1:19970 orbitlm "$L" 2>&1 | grep -v Warning
  pkill -f llama-server; sleep 3
}

pkill -f llama-server 2>/dev/null; pkill -f "vllm.entrypoints" 2>/dev/null; sleep 5
prefill_gguf /root/orbitlm-Q8_0.gguf q8nogil q8_0 q8_0
prefill_gguf /root/orbitlm-Q4_K_M.gguf q4nogil q8_0 q4_0

# RU on vLLM FP8 4-pass
nohup /root/orbitlm-serve.sh 19980 26624 4 fp8 /root/ru-vllm4.log 127.0.0.1 >/dev/null 2>&1 &
h=$(wait_health 19980); echo "=== ru vllm4 health=$h ==="
[ "$h" = "200" ] && /root/venvs/orbitlm/bin/python "$RU" http://127.0.0.1:19980 orbitlm vllm4 2>&1 | grep -v Warning
pkill -f "vllm.entrypoints"; sleep 4

ru_gguf /root/orbitlm-Q8_0.gguf q8 q8_0 q8_0
ru_gguf /root/orbitlm-Q4_K_M.gguf q4 q8_0 q4_0
echo ALL_DONE
