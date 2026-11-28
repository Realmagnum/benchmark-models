#!/bin/bash
# ORBITLM experiment runner (WSL side). Artifacts and versions: see manifest.yaml.
# usage: run.sh speed|context|quality|quality-all [LIMIT]
set -uo pipefail
TOOLS=/mnt/d/!Projects/benchmark-models/experiments/ORBITLM/tools
C=/root/cuda-libs/nvidia/cu13
export LD_LIBRARY_PATH="$C/lib:${LD_LIBRARY_PATH:-}"
GGUF=/mnt/d/AI/models/hf/ai-forever/OrbitLM-1.8B-Thinking/gguf

stage=${1:-speed}
limit=${2:-50}

free_gpu() {
  pkill -f "llama-server" 2>/dev/null
  pkill -f "vllm.entrypoints" 2>/dev/null
  sleep 5
  nvidia-smi --query-gpu=memory.used,memory.free --format=csv,noheader
}

case "$stage" in
  speed)
    free_gpu
    bash /root/run-math500.sh vllm4 1 >/dev/null 2>&1 || true   # warm the engine only
    /root/venvs/orbitlm/bin/python "$TOOLS/bench-orbitlm.py" http://127.0.0.1:19800 orbitlm
    ;;
  context)
    free_gpu
    bash "$TOOLS/kv-slope.sh" "$GGUF/orbitlm-Q8_0.gguf" q8_q8kv q8_0 q8_0
    bash "$TOOLS/kv-slope.sh" "$GGUF/orbitlm-Q8_0.gguf" q8_q4kv q8_0 q4_0
    bash "$TOOLS/kv-slope.sh" "$GGUF/orbitlm-Q4_K_M.gguf" q4_q8kv q8_0 q8_0
    bash "$TOOLS/kv-slope.sh" "$GGUF/orbitlm-Q4_K_M.gguf" q4_q4kv q8_0 q4_0
    bash "$TOOLS/yarn-probe.sh" "$GGUF/orbitlm-Q4_K_M.gguf" q4_ceiling 44032 1.344 q8_0 q4_0
    bash "$TOOLS/yarn-probe.sh" "$GGUF/orbitlm-Q8_0.gguf" q8_ceiling 41984 1.281 q8_0 q4_0
    ;;
  quality)
    free_gpu
    bash "$TOOLS/run-math500.sh" vllm4 "$limit"
    ;;
  quality-all)
    free_gpu
    bash "$TOOLS/run-math500.sh" vllm4 "$limit"
    bash "$TOOLS/run-math500.sh" llamacpp-q8 "$limit"
    bash "$TOOLS/run-math500.sh" llamacpp-q4 "$limit"
    ;;
  *)
    echo "unknown stage: $stage"; exit 2 ;;
esac
