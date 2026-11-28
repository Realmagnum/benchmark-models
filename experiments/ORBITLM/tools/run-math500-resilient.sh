#!/bin/bash
# Resilient MATH-500 run: restarts the engine on a fresh port and resumes from JSONL.
# usage: run-math500-resilient.sh VARIANT [LIMIT]
set -uo pipefail
V=$1; LIMIT=${2:-50}; MAXTOK=${MAXTOK:-8192}
C=/root/cuda-libs/nvidia/cu13
export LD_LIBRARY_PATH="$C/lib:${LD_LIBRARY_PATH:-}"
BIN=/root/llama-ouro/build/bin
OUT=/root/math500-$V-max$MAXTOK.json

start_server() {
  local port=$1
  pkill -f llama-server 2>/dev/null
  pkill -f vllm.entrypoints 2>/dev/null
  sleep 5
  case $V in
    vllm4)
      nohup /root/orbitlm-serve.sh "$port" 26624 4 fp8 "/root/m-$V.log" 127.0.0.1 >/dev/null 2>&1 & ;;
    vllm3)
      nohup /root/orbitlm-serve.sh "$port" 30720 3 fp8 "/root/m-$V.log" 127.0.0.1 >/dev/null 2>&1 & ;;
    llamacpp-q8)
      nohup $BIN/llama-server -m /root/orbitlm-Q8_0.gguf -c 32768 -ctk q8_0 -ctv q8_0 \
        -ngl 99 -np 1 -fa on --host 127.0.0.1 --port "$port" --alias orbitlm > "/root/m-$V.log" 2>&1 & ;;
    llamacpp-q4)
      nohup $BIN/llama-server -m /root/orbitlm-Q4_K_M.gguf -c 32768 -ctk q8_0 -ctv q4_0 \
        -ngl 99 -np 1 -fa on --host 127.0.0.1 --port "$port" --alias orbitlm > "/root/m-$V.log" 2>&1 & ;;
    *) echo "unknown variant $V"; return 1 ;;
  esac
  for i in $(seq 1 60); do
    sleep 4
    c=$(curl -s -o /dev/null -w '%{http_code}' --max-time 4 "http://127.0.0.1:$port/health")
    [ "$c" = "200" ] && return 0
  done
  return 1
}

for attempt in 1 2 3 4; do
  port=$((19910 + attempt * 2))
  echo "=== $V attempt=$attempt port=$port $(date -Is) ==="
  if ! start_server "$port"; then echo "server_start_failed"; continue; fi
  /root/venvs/orbitlm/bin/python /mnt/d/!Projects/llama-swap/profiles/math500-bench.py \
    "http://127.0.0.1:$port" orbitlm --limit "$LIMIT" --stratify --maxtok "$MAXTOK" --out "$OUT"
  rc=$?
  echo "math_rc=$rc"
  [ $rc -eq 0 ] && break
  sleep 10
done
pkill -f llama-server 2>/dev/null
pkill -f vllm.entrypoints 2>/dev/null
sleep 3
echo "VARIANT_DONE $V $(date -Is)"
