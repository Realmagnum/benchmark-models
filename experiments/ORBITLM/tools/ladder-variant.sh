#!/bin/bash
# Prefill ladder with prefix caching disabled, with port retries.
# usage: ladder-variant.sh bf16|fp8-4p|fp8-3p
set -uo pipefail
V=$1
LOG=/root/ladder-$V.log
MODEL=/mnt/d/AI/models/hf/ai-forever/OrbitLM-1.8B-Thinking

pkill -f "vllm.entrypoints" 2>/dev/null
pkill -f "llama-server" 2>/dev/null
sleep 5
nvidia-smi --query-gpu=memory.used,memory.free --format=csv,noheader

for attempt in 1 2 3; do
  PORT=$((19900 + attempt * 2))
  case "$V" in
    bf16)      CTX=16384; SIZES=4000,8000,12000,15000
               EXTRA=(--gpu-memory-utilization 0.92) ;;
    fp8-4p)    CTX=26624; SIZES=4000,8000,12000,16000,24000,26400
               EXTRA=(--quantization fp8 --gpu-memory-utilization 0.94) ;;
    fp8-3p)    CTX=30720; SIZES=4000,8000,12000,16000,24000,30000
               EXTRA=(--quantization fp8 --gpu-memory-utilization 0.94 --hf-overrides '{"total_ut_steps": 3}') ;;
    *) echo "unknown variant"; exit 2 ;;
  esac
  pkill -f "vllm.entrypoints" 2>/dev/null; sleep 4
  nohup /root/venvs/orbitlm/bin/python -m vllm.entrypoints.openai.api_server \
    --host 127.0.0.1 --port $PORT --model "$MODEL" --served-model-name orbitlm \
    --trust-remote-code --reasoning-parser qwen3 --kv-cache-dtype fp8 \
    --max-num-seqs 2 --no-enable-prefix-caching --max-model-len $CTX "${EXTRA[@]}" \
    > "$LOG" 2>&1 &
  ok=0
  for i in $(seq 1 60); do
    sleep 4
    code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 4 "http://127.0.0.1:$PORT/health")
    [ "$code" = "200" ] && { ok=1; break; }
  done
  echo "=== $V attempt=$attempt port=$PORT ctx=$CTX health=$code prefix_cache=off ==="
  if [ "$ok" = "1" ]; then
    /root/venvs/orbitlm/bin/python /mnt/d/!Projects/llama-swap/profiles/ladder-orbitlm.py \
      "http://127.0.0.1:$PORT" orbitlm "$SIZES" 2>&1 | grep -v Warning
    nvidia-smi --query-gpu=memory.used,memory.free --format=csv,noheader
    pkill -f "vllm.entrypoints"
    echo "DONE $V"
    exit 0
  fi
done
echo "FAILED $V"
exit 1
