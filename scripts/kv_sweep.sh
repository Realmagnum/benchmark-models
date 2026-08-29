#!/bin/bash
# KV-свип на длинном контексте для одной модели (fit-режим)
# kv_sweep.sh <server> <model> <label> <ctx_tokens> <kv1 kv2 ...>
SERVER="$1"; MODEL="$2"; LABEL="$3"; CTX="${4:-100000}"; shift 4
export PATH="/c/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.8/bin:$PATH"
cd "$(dirname "$0")"
for KV in "$@"; do
  "$SERVER" -m "$MODEL" --fit on --fit-ctx 262144 -c 131072 -np 1 -ctk "$KV" -ctv "$KV" -fa on -t 12 -b 2048 -ub 512 --jinja --spec-type draft-mtp --spec-draft-n-min 1 --spec-draft-n-max 3 --chat-template-kwargs '{"enable_thinking":false}' --host 127.0.0.1 --port 8112 > "../downloads/kv_${LABEL}_${KV}.log" 2>&1 &
  SRV=$!
  for i in $(seq 1 150); do curl -s -m 2 http://127.0.0.1:8112/health 2>/dev/null | grep -q ok && break; sleep 1; done
  echo "=== $LABEL KV=$KV @${CTX} ==="
  python test_longctx.py "http://127.0.0.1:8112" "$CTX" 2>&1 | grep -E "prompt_n|predicted_n|всё время|ОШИБКА"
  kill $SRV 2>/dev/null; sleep 3
done
echo "=== KV SWEEP $LABEL ГОТОВО ==="
