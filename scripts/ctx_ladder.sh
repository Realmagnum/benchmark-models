#!/bin/bash
# Лесенка контекстов для Qwen3.6-35B-A3B-MTP-TQ3_4S (CUDA 12.8 сборка)
SERVER="/d/!Projects/benchmark-models/runtime-tq3/build-cu12/bin/Release/llama-server.exe"
MODEL="D:/LMStudio/models/YTan2000/Qwen3.6-35B-A3B-MTP-TQ3_4S/Qwen3.6-35B-A3B-MTP-TQ3_4S.gguf"
MMPROJ="D:/LMStudio/models/YTan2000/Qwen3.6-35B-A3B-MTP-TQ3_4S/mmproj-BF16.gguf"
export PATH="/c/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.8/bin:$PATH"

COMMON_ARGS="-ngl 99 -np 1 -ctk q4_0 -ctv tq3_0 -fa on --jinja --no-mmproj-offload --spec-type draft-mtp --spec-draft-n-min 1 --spec-draft-n-max 2 --reasoning off --reasoning-budget 0 --reasoning-format deepseek --host 127.0.0.1 --port 8095"

vram() { nvidia-smi --query-gpu=memory.used --format=csv,noheader 2>/dev/null | tr -d ' MiB'; }

for CTX in 98304 131072 163840 196608 229376 262144; do
  LOG="/d/!Projects/benchmark-models/downloads/ctx_test_${CTX}.log"
  rm -f "$LOG"
  "$SERVER" -m "$MODEL" --mmproj "$MMPROJ" -c $CTX $COMMON_ARGS > "$LOG" 2>&1 &
  SRV_PID=$!
  sleep 14
  if kill -0 $SRV_PID 2>/dev/null && curl -s -m 3 http://127.0.0.1:8095/health | grep -q '"ok"'; then
    V=$(vram)
    echo "CTX $CTX: OK, VRAM=${V} MiB"
    # краткий запрос для проверки работоспособности
    curl -s -m 120 http://127.0.0.1:8095/v1/chat/completions -H "Content-Type: application/json" \
      -d '{"messages":[{"role":"user","content":"Скажи 2+2"}],"max_tokens":16,"temperature":0}' \
      | python -c "import json,sys; d=json.load(sys.stdin); print('    ответ:', d['choices'][0]['message']['content'][:50])" 2>/dev/null || echo "    ответ: ОШИБКА"
  else
    echo "CTX $CTX: FAIL"
    grep -iE "out of memory|CUDA error|failed|error" "$LOG" | head -3
  fi
  kill $SRV_PID 2>/dev/null
  taskkill //F //PID $SRV_PID 2>/dev/null
  sleep 2
done
echo "=== ЛЕСЕНКА ЗАВЕРШЕНА ==="
