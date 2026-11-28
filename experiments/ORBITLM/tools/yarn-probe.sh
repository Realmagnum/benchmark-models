#!/bin/bash
# Load a GGUF with an extended context (RoPE scaling) and run a needle probe.
# usage: yarn-probe.sh MODEL LABEL CTX SCALE KVK KVV
set -uo pipefail
MODEL=$1; LABEL=$2; CTX=$3; SCALE=$4; KVK=${5:-q8_0}; KVV=${6:-q4_0}
C=/root/cuda-libs/nvidia/cu13
export LD_LIBRARY_PATH="$C/lib:${LD_LIBRARY_PATH:-}"
BIN=/root/llama-ouro/build/bin
PORT=19620
LOG=/root/yarn-$LABEL.log

pkill -f "llama-server" 2>/dev/null
sleep 3
if [ "$SCALE" = "none" ]; then
  ROPE=""
else
  ROPE="--rope-scaling yarn --rope-scale $SCALE"
fi
nohup $BIN/llama-server -m "$MODEL" -c "$CTX" -ctk "$KVK" -ctv "$KVV" \
  -ngl 99 -np 1 -fa on $ROPE --host 127.0.0.1 --port "$PORT" --alias orbitlm > "$LOG" 2>&1 &
for i in $(seq 1 180); do
  sleep 3
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 3 "http://127.0.0.1:$PORT/health")
  [ "$code" = "200" ] && break
done
used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | tr -d ' ')
echo "=== $LABEL ctx=$CTX scale=$SCALE kv=$KVK/$KVV health=$code vram_mib=$used ==="
grep -iE "rope|yarn|n_ctx|error" "$LOG" | tail -4
if [ "$code" != "200" ]; then tail -12 "$LOG"; pkill -f llama-server; exit 1; fi
/root/venvs/orbitlm/bin/python /mnt/d/!Projects/llama-swap/profiles/niah-orbitlm.py "http://127.0.0.1:$PORT" orbitlm $((CTX - 2000)) 2>&1 | grep -v Warning
pkill -f "llama-server"
echo "DONE $LABEL"
