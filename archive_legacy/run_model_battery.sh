#!/bin/bash
# Батарея для одной модели: старт сервера → run_battery.sh → стоп
# run_model_battery.sh <server.exe> <model.gguf> <port> <label> [extra args...]
SERVER="$1"; MODEL="$2"; PORT="$3"; LABEL="$4"; shift 4
export PATH="/c/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.8/bin:$PATH"
cd "$(dirname "$0")"
# ГРАБЛИ: для больших моделей НЕ использовать -ngl 99 (сливает эксперты в RAM) — fit сам подбирает сплит
"$SERVER" -m "$MODEL" --fit on --fit-ctx 262144 -c 32768 -np 1 -ctk q4_0 -ctv q4_0 -fa on -t 12 -b 4096 -ub 512 --jinja "$@" --host 127.0.0.1 --port "$PORT" > "../downloads/batt_${LABEL}.log" 2>&1 &
SRV=$!
OK=0
for i in $(seq 1 180); do
  curl -s -m 2 "http://127.0.0.1:$PORT/health" 2>/dev/null | grep -q ok && OK=1 && break
  sleep 1
done
if [ "$OK" = "1" ]; then
  bash run_battery.sh "http://127.0.0.1:$PORT" "$LABEL"
else
  echo "!!! $LABEL: сервер не поднялся за 180с"; tail -8 "../downloads/batt_${LABEL}.log"
fi
kill $SRV 2>/dev/null; wait $SRV 2>/dev/null; sleep 3
echo "=== $LABEL ГОТОВО ==="
