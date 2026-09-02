#!/bin/bash
# B12: согласование fit-ctx с -c для Q4_K_XL (RTX 4060 Ti)
# Гипотеза: --fit-ctx 262144 при -c 131072 заставляет fit резервировать KV на 262k,
# вытесняя веса в RAM → TG 22-34 вместо 54.9.
# A/B: (A) fit-ctx 262144 (как в start_q4xl_fit.bat), (B) fit-ctx 131072 (= -c).
set -u
export PATH="/c/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.8/bin:$PATH"
BIN="D:/!Projects/benchmark-models/runtime-mainline/build-cu12/bin/Release/llama-server.exe"
MODEL="D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/Qwen3.6-35B-A3B-MTP-UD-Q4_K_XL.gguf"
# без mmproj, чтобы изолировать только влияние fit-ctx
LOG="D:/!Projects/benchmark-models/downloads"
nvidia-smi --lock-gpu-clocks=2800 >/dev/null 2>&1

run_case() {
  local tag="$1" fitctx="$2"
  local port=8095
  echo "=== $tag: fit-ctx=$fitctx, -c=131072 ==="
  "$BIN" -m "$MODEL" --alias local --fit on --fit-ctx "$fitctx" -c 131072 -np 1 \
    -ctk q4_0 -ctv q4_0 -fa on -t 12 -b 2048 -ub 512 --jinja \
    --spec-type draft-mtp --spec-draft-n-min 1 --spec-draft-n-max 3 \
    --chat-template-kwargs '{"enable_thinking":false}' \
    --host 127.0.0.1 --port "$port" > "$LOG/b12_${tag}.log" 2>&1 &
  local SRV=$!
  # ждём готовности
  for i in $(seq 1 60); do
    curl -s -m 2 "http://127.0.0.1:$port/health" 2>/dev/null | grep -q ok && break
    sleep 1
  done
  nvidia-smi --query-gpu=memory.used --format=csv,noheader
  # 3 прогона test_speed для устойчивости
  for r in 1 2 3; do
    python "D:/!Projects/benchmark-models/scripts/test_speed.py" "http://127.0.0.1:$port" 2>&1 | grep -E "TG|PREFILL" | sed "s/^/  [$tag run$r] /"
  done
  # VRAM при работе
  nvidia-smi --query-gpu=memory.used --format=csv,noheader | sed 's/^/  VRAM: /'
  kill $SRV 2>/dev/null
  sleep 3
  netstat -ano | grep LISTENING | grep ":$port " >/dev/null && { taskkill /F /IM llama-server.exe >/dev/null 2>&1; sleep 3; }
}

run_case A_fit262k 262144
run_case B_fit131k 131072
echo B12_DONE
