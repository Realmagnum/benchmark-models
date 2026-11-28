#!/bin/bash
# CPU-only benchmarks for the Ouro GGUF quants: prefill, decode, decode at depth, RAM.
set -uo pipefail
BIN=/root/llama-ouro/build-cpu/bin
THREADS=$(nproc)
echo "cpu_threads=$THREADS"
for Q in Q8_0 Q4_K_M; do
  M=/root/orbitlm-$Q.gguf
  echo "=== $Q size=$(stat -c %s "$M") ==="
  echo "--- prefill 512/2048/4096 + decode 128 ---"
  $BIN/llama-bench -m "$M" -p 512,2048,4096 -n 128 -t "$THREADS" -r 2 2>&1 | tail -10
  echo "--- decode 128 at KV depth 4096 ---"
  $BIN/llama-bench -m "$M" -p 0 -n 128 -d 4096 -t "$THREADS" -r 1 2>&1 | tail -5
done

echo "=== RAM footprint (llama-server, -c 32768) ==="
for spec in "Q8_0 q8_0 q8_0" "Q4_K_M q8_0 q4_0"; do
  set -- $spec
  Q=$1; KVK=$2; KVV=$3
  pkill -f llama-server; sleep 3
  nohup $BIN/llama-server -m /root/orbitlm-$Q.gguf -c 32768 -ctk "$KVK" -ctv "$KVV" \
    -ngl 0 -np 1 -t "$THREADS" --host 127.0.0.1 --port 19960 --alias orbitlm > /root/cpu-ram-$Q.log 2>&1 &
  for i in $(seq 1 120); do sleep 3; code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 3 http://127.0.0.1:19960/health); [ "$code" = "200" ] && break; done
  pid=$(pgrep -f "llama-server.*19960" | head -1)
  rss=$(ps -o rss= -p "$pid" | tr -d ' ')
  echo "$Q kv=$KVK/$KVV ctx=32768 health=$code rss_gib=$(awk "BEGIN{printf \"%.2f\", $rss/1048576}")"
  pkill -f llama-server; sleep 3
done
echo DONE
