#!/bin/bash
# Book-тест одной конфигурации: старт сервера → тест → стоп
# run_book.sh <server.exe> <model.gguf> <port> <kv> <label> [extra flags...]
SERVER="$1"; MODEL="$2"; PORT="$3"; KV="$4"; LABEL="$5"; shift 5
export PATH="/c/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.8/bin:$PATH"
cd "$(dirname "$0")"
"$SERVER" -m "$MODEL" -ngl 99 -c 131072 -np 1 -ctk "$KV" -ctv "$KV" -fa on --jinja "$@" --host 127.0.0.1 --port "$PORT" > "../downloads/book_${LABEL}.log" 2>&1 &
SRV=$!
OK=0
for i in $(seq 1 180); do
  curl -s -m 2 "http://127.0.0.1:$PORT/health" 2>/dev/null | grep -q ok && OK=1 && break
  sleep 1
done
if [ "$OK" = "1" ]; then
  python book_test.py "http://127.0.0.1:$PORT" "$LABEL" "../corpus/pg2600_slice.txt" "$LABEL"
else
  echo "!!! сервер не поднялся за 180с"; tail -5 "../downloads/book_${LABEL}.log"
fi
kill $SRV 2>/dev/null; wait $SRV 2>/dev/null; sleep 3
echo "=== КОНФИГ $LABEL ЗАВЕРШЁН ==="
