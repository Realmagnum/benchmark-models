#!/bin/bash
# Autonomous: 3-pass prefill ladder, 3-pass MATH-500 (8192), and the missing Q4 GGUF prefill.
export MAXTOK=8192
echo "=== 3P START $(date -Is) ==="
bash /root/ladder-variant.sh fp8-3p
bash /root/run-math500-resilient.sh vllm3 50

C=/root/cuda-libs/nvidia/cu13
export LD_LIBRARY_PATH="$C/lib:${LD_LIBRARY_PATH:-}"
BIN=/root/llama-ouro/build/bin
pkill -f llama-server 2>/dev/null; pkill -f vllm.entrypoints 2>/dev/null; sleep 5
for attempt in 1 2 3; do
  P=$((19950 + attempt * 2))
  nohup $BIN/llama-server -m /root/orbitlm-Q4_K_M.gguf -c 32768 -ctk q8_0 -ctv q4_0 \
    -ngl 99 -np 1 -fa on --host 127.0.0.1 --port $P --alias orbitlm > /root/ladder-q4retry.log 2>&1 &
  ok=0
  for i in $(seq 1 60); do sleep 4; c=$(curl -s -o /dev/null -w '%{http_code}' --max-time 4 "http://127.0.0.1:$P/health"); [ "$c" = "200" ] && { ok=1; break; }; done
  echo "=== q4 prefill attempt=$attempt port=$P health=$c ==="
  if [ "$ok" = "1" ]; then
    /root/venvs/orbitlm/bin/python /mnt/d/!Projects/llama-swap/profiles/ladder-orbitlm.py http://127.0.0.1:$P orbitlm 8000,16000,24000,30000 2>&1 | grep -v Warning
    break
  fi
done
pkill -f llama-server 2>/dev/null
echo "=== 3P DONE $(date -Is) ==="
echo ALL_3P_DONE
