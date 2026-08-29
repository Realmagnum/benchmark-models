#!/bin/bash
# Сканирование максимального контекста модели: попытки -c 131072..327680
# maxctx_scan.sh <server> <model> <label> <full|fit> [kv] [extra...]
SERVER="$1"; MODEL="$2"; LABEL="$3"; MODE="$4"; KV="${5:-q4_0}"; shift 5
export PATH="/c/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.8/bin:$PATH"
cd "$(dirname "$0")"
for CTX in 131072 196608 262144 327680; do
  if [ "$MODE" = "fit" ]; then
    ARGS=(--fit on --fit-ctx 262144)
  else
    ARGS=(-ngl 99)
  fi
  "$SERVER" -m "$MODEL" "${ARGS[@]}" -c "$CTX" -np 1 -ctk "$KV" -ctv "$KV" -fa on -t 12 -b 2048 -ub 512 --jinja "$@" --host 127.0.0.1 --port 8111 > "../downloads/maxctx_${LABEL}_${KV}_${CTX}.log" 2>&1 &
  SRV=$!
  OK=0
  for i in $(seq 1 150); do
    curl -s -m 2 http://127.0.0.1:8111/health 2>/dev/null | grep -q ok && OK=1 && break
    sleep 1
  done
  if [ "$OK" = "1" ]; then
    V=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader | awk -F' MiB' '{print $1}')
    # малый запрос: работает ли слот
    R=$(curl -s -m 60 http://127.0.0.1:8111/completion -H "Content-Type: application/json" -d '{"prompt":"2+2=?","n_predict":8,"temperature":0}' 2>/dev/null | python -c "import json,sys; d=json.load(sys.stdin); print('OK', d.get('content','')[:30])" 2>/dev/null || echo "ERR")
    echo "$LABEL ctx=$CTX → ЗАГРУЗИЛСЯ, VRAM=${V}MiB, ответ: $R"
  else
    echo "$LABEL ctx=$CTX (KV=$KV) → НЕ ЗАГРУЗИЛСЯ"
    tail -2 "../downloads/maxctx_${LABEL}_${KV}_${CTX}.log" | cut -c1-120
  fi
  kill $SRV 2>/dev/null; wait $SRV 2>/dev/null; sleep 3
done
echo "=== MAXCTX $LABEL (KV=$KV) ГОТОВО ==="
