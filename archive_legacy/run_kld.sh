#!/bin/bash
# KLD-деградация квантов Qwen3.6-35B-A3B: llama-perplexity + pg2600_slice (англ. корпус, ~110k ток)
# ЭТАП 1: референсные логиты с Q8_0 (наш прокси fp16 — fp16 не влезает в RAM+VRAM для MoE 35B)
# ЭТАП 2: KLD каждой квантованной модели против референса
# Использование: bash run_kld.sh [этап: ref|quant] [модель...]
set -u
export PATH="/c/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.8/bin:$PATH"
BIN="D:/!Projects/benchmark-models/runtime-mainline/build-cu12/bin/Release/llama-perplexity.exe"
CORPUS="D:/!Projects/benchmark-models/corpus/pg2600_slice.txt"
OUT="D:/!Projects/benchmark-models/downloads/kld"
mkdir -p "$OUT"
CHUNKS="${CHUNKS:-40}"   # 40 чанков × 2048 ток = ~82k ток; логит-файл ≈ tokens*vocab*2Б
# vocab Qwen3.6 ≈ 248k → 82k*248k*2Б ≈ 40 ГБ — МНОГО. Поэтому CHUNKS=12 (~25k ток → ~12 ГБ)
CHUNKS="${CHUNKS:-12}"

STAGE="$1"; shift

run_one() {
  local model="$1" label="$2" extra="${3:-}"
  echo "=== $label ==="
  nvidia-smi --lock-gpu-clocks=2800 >/dev/null 2>&1
  if [ "$STAGE" = "ref" ]; then
    "$BIN" -m "$model" -f "$CORPUS" --kl-divergence-base "$OUT/ref_${label}.kld" \
      -c 2048 -b 2048 -ub 512 -ngl 99 -t 12 --chunks "$CHUNKS" $extra > "$OUT/log_ref_${label}.txt" 2>&1
  else
    "$BIN" -m "$model" -f "$CORPUS" --kl-divergence-base "$OUT/ref_Q8_0.kld" --kl-divergence \
      -c 2048 -b 2048 -ub 512 -ngl 99 -t 12 --chunks "$CHUNKS" $extra > "$OUT/log_kld_${label}.txt" 2>&1
  fi
  grep -E "Mean KLD|Perplexity|error|failed" "$OUT"/log_*${label}.txt | tail -5
}

case "$STAGE" in
  ref)
    # Референс: Q8_0 non-MTP (ближайший к fp16, влезает в 64ГБ RAM при CPU-режиме)
    run_one "D:/LMStudio/models/lmstudio-community/Qwen3.6-35B-A3B-GGUF/Qwen3.6-35B-A3B-Q4_K_M.gguf" DUMMY >/dev/null 2>&1 || true
    ;;
  quant)
    for m in "$@"; do
      label=$(basename "$m" .gguf)
      run_one "$m" "$label"
    done
    ;;
esac
echo DONE_STAGE_"$STAGE"
