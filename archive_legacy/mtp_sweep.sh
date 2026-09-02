#!/bin/bash
# MTP-свип: сервер с разными --spec-draft-n-max, замер PP/TG, перезапуск между прогонами
# Использование:
#   bash mtp_sweep.sh <llama-server.exe> <model.gguf> <port> <kv: q8_0|q4_0> [n_max ...]
#     n_max = 0 → MTP выключен (без --spec-type)
#     по умолчанию: 0 1 2 3 4 5 6
# Доп. флаги рантайма задаются через переменную EXTRA (пример: EXTRA="--reasoning off --no-mmproj-offload")
# Количество GPU-слоёв: NGL (по умолчанию 99; для CPU-теста NGL=0)
SERVER="$1"; MODEL="$2"; PORT="$3"; KV="${4:-q8_0}"; NGL="${NGL:-99}"; shift 4
NMAX_LIST=("$@"); [ ${#NMAX_LIST[@]} -eq 0 ] && NMAX_LIST=(0 1 2 3 4 5 6)
export PATH="/c/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.8/bin:$PATH"
cd "$(dirname "$0")"

for N in "${NMAX_LIST[@]}"; do
  if [ "$N" = "0" ]; then
    SPEC=()
    LABEL="off"
  else
    SPEC=(--spec-type draft-mtp --spec-draft-n-min 1 --spec-draft-n-max "$N")
    LABEL="n=$N"
  fi
  echo "===== MTP $LABEL ====="
  "$SERVER" -m "$MODEL" -ngl 99 -c 4096 -np 1 -ctk "$KV" -ctv "$KV" -fa on --jinja \
    ${EXTRA:-} "${SPEC[@]}" --host 127.0.0.1 --port "$PORT" > "mtp_sweep_${LABEL//=/}.log" 2>&1 &
  SRV=$!
  OK=0
  for i in $(seq 1 180); do
    if curl -s -m 2 "http://127.0.0.1:$PORT/health" 2>/dev/null | grep -q ok; then OK=1; break; fi
    sleep 1
  done
  if [ "$OK" = "1" ]; then
    python test_speed.py "http://127.0.0.1:$PORT"
  else
    echo "!!! сервер не поднялся за 180с — лог:"; tail -5 "mtp_sweep_${LABEL//=/}.log"
  fi
  kill $SRV 2>/dev/null; wait $SRV 2>/dev/null
  sleep 3   # пауза на освобождение VRAM драйвером
done
echo "=== СВИП ГОТОВ ==="
