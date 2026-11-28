#!/bin/bash
# Run the stratified 50-problem MATH-500 subset on one OrbitLM variant.
# usage: run-math500.sh vllm4|vllm3|llamacpp-q8|llamacpp-q4 [LIMIT]
set -uo pipefail
VARIANT=$1
LIMIT=${2:-50}
C=/root/cuda-libs/nvidia/cu13
export LD_LIBRARY_PATH="$C/lib:${LD_LIBRARY_PATH:-}"
BIN=/root/llama-ouro/build/bin
LOG=/root/math500-$VARIANT.log
OUT=/root/math500-$VARIANT.json

pkill -f "llama-server" 2>/dev/null
pkill -f "vllm.entrypoints" 2>/dev/null
sleep 5

case "$VARIANT" in
  vllm4)  PORT=19800; nohup /root/orbitlm-serve.sh 19800 26624 4 fp8 "$LOG" 127.0.0.1 >/dev/null 2>&1 & ;;
  vllm3)  PORT=19805; nohup /root/orbitlm-serve.sh 19805 30720 3 fp8 "$LOG" 127.0.0.1 >/dev/null 2>&1 & ;;
  llamacpp-q8) PORT=19810
    nohup $BIN/llama-server -m /root/orbitlm-Q8_0.gguf -c 32768 -ctk q8_0 -ctv q8_0 \
      -ngl 99 -np 1 -fa on --host 127.0.0.1 --port "$PORT" --alias orbitlm > "$LOG" 2>&1 & ;;
  llamacpp-q4) PORT=19815
    nohup $BIN/llama-server -m /root/orbitlm-Q4_K_M.gguf -c 32768 -ctk q8_0 -ctv q4_0 \
      -ngl 99 -np 1 -fa on --host 127.0.0.1 --port "$PORT" --alias orbitlm > "$LOG" 2>&1 & ;;
  *) echo "unknown variant $VARIANT"; exit 2 ;;
esac

for i in $(seq 1 180); do
  sleep 5
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 4 "http://127.0.0.1:$PORT/health")
  [ "$code" = "200" ] && break
done
echo "=== $VARIANT port=$PORT health=$code $(date -Is) ==="
nvidia-smi --query-gpu=memory.used,memory.free --format=csv,noheader
if [ "$code" != "200" ]; then tail -20 "$LOG"; exit 1; fi

/root/venvs/orbitlm/bin/python /mnt/d/!Projects/llama-swap/profiles/math500-bench.py \
  "http://127.0.0.1:$PORT" orbitlm --limit "$LIMIT" --stratify --out "$OUT" 2>&1 | grep -v Warning
echo "MATH500_EXIT=$?"
pkill -f "llama-server" 2>/dev/null
pkill -f "vllm.entrypoints" 2>/dev/null
sleep 3
echo "DONE $VARIANT"
