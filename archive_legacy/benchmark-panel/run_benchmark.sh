#!/bin/bash
# ============================================================
# RTX 4060 Ti 16GB — llama.cpp Benchmark Suite
# Target: 262144 context, find max throughput
# ============================================================

BIN="/run/media/realmagnum/Data/Ubuntu/llama.cpp/build/bin"
MODELS="/run/media/realmagnum/Data/Ubuntu/models"
RESULTS="/run/media/realmagnum/Data/Ubuntu/benchmark/results"
mkdir -p "$RESULTS"

# Model paths
QWEN_Q4KM="$MODELS/lmstudio-community/Qwen3.6-35B-A3B-GGUF/Qwen3.6-35B-A3B-Q4_K_M.gguf"
QWEN_MMPROJ="$MODELS/lmstudio-community/Qwen3.6-35B-A3B-GGUF/mmproj-Qwen3.6-35B-A3B-BF16.gguf"
QWEN_MTP_Q3KL="$MODELS/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/Qwen3.6-35B-A3B-MTP-UD-Q3_K_XL.gguf"
QWEN_MTP_Q4KL="$MODELS/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/Qwen3.6-35B-A3B-MTP-UD-Q4_K_XL.gguf"
QWEN_Q3KL="$MODELS/unsloth/Qwen3.6-35B-A3B-GGUF/Qwen3.6-35B-A3B-UD-Q3_K_XL.gguf"
QWEN_Q4KL="$MODELS/unsloth/Qwen3.6-35B-A3B-GGUF/Qwen3.6-35B-A3B-UD-Q4_K_XL.gguf"
QWEN_MMPROJ_UNSLOTH="$MODELS/unsloth/Qwen3.6-35B-A3B-GGUF/mmproj-Qwen3.6-35B-A3B-BF16.gguf"
QWEN_MMPROJ_F32="$MODELS/unsloth/Qwen3.6-35B-A3B-GGUF/mmproj-F32.gguf"

# Results CSV
CSV="$RESULTS/benchmark_results.csv"
echo "test_name,model,quant,ctx,batch,ubatch,parallel,cpu_moe,cache_type,speculative,fit,mmap,pp_avg,tg_avg,speed_tps,notes" > "$CSV"

run_bench() {
    local name="$1"
    local model="$2"
    local mmproj="$3"
    shift 3
    local extra_args="$@"
    
    echo "=========================================="
    echo "TEST: $name"
    echo "Model: $(basename $model)"
    echo "Extra: $extra_args"
    echo "=========================================="
    
    local outfile="$RESULTS/${name}.txt"
    
    # Use llama-bench for consistent measurement
    # pp512 = prompt processing 512 tokens, tg128 = text generation 128 tokens
    timeout 600 $BIN/llama-bench \
        -m "$model" \
        -c 262144 \
        -ngl 99 \
        -fa 1 \
        -t $(nproc) \
        -p 512 -n 128 \
        -r 2 \
        --output csv \
        $extra_args \
        2>&1 | tee "$outfile"
    
    # Extract results
    local pp=$(grep -oP 'pp\d+:\s*\K[\d.]+' "$outfile" | tail -1)
    local tg=$(grep -oP 'tg\d+:\s*\K[\d.]+' "$outfile" | tail -1)
    
    if [ -z "$pp" ]; then
        pp=$(grep "prompt eval" "$outfile" | grep -oP '[\d.]+(?= tokens/s)' | tail -1)
    fi
    if [ -z "$tg" ]; then
        tg=$(grep "eval" "$outfile" | grep -oP '[\d.]+(?= tokens/s)' | tail -1)
    fi
    
    echo "$name,$(basename $model .gguf),,$(echo $extra_args | grep -oP 'ctk \K\S+'),,,,$pp,$tg" >> "$CSV"
    echo ""
    echo ">>> RESULT: pp=$pp t/s, tg=$tg t/s"
    echo ""
    
    sleep 5  # Cool down GPU
}

# ============================================================
# PHASE 1: Baseline — Compare all models at 262K context
# ============================================================
echo ""
echo "====== PHASE 1: BASELINE COMPARISON (262K ctx) ======"
echo ""

# Test 1: Qwen3.6-35B Q4_K_M (lmstudio-community)
run_bench "01_baseline_qwen35b_q4km" "$QWEN_Q4KM" "$QWEN_MMPROJ" \
    -ctk q8_0 -ctv q8_0 \
    --batch-size 2048 --ubatch-size 512

# Test 2: Qwen3.6-35B Q4_K_XL (unsloth)
run_bench "02_baseline_qwen35b_q4kl_unsloth" "$QWEN_Q4KL" "$QWEN_MMPROJ_F32" \
    -ctk q8_0 -ctv q8_0 \
    --batch-size 2048 --ubatch-size 512

# Test 3: Qwen3.6-35B Q3_K_XL (unsloth)
run_bench "03_baseline_qwen35b_q3kl_unsloth" "$QWEN_Q3KL" "$QWEN_MMPROJ_UNSLOTH" \
    -ctk q8_0 -ctv q8_0 \
    --batch-size 2048 --ubatch-size 512

# Test 4: Qwen3.6-35B MTP Q3_K_XL (speculative)
run_bench "04_baseline_qwen35b_mtp_q3kl" "$QWEN_MTP_Q3KL" "$QWEN_MMPROJ_UNSLOTH" \
    -ctk q8_0 -ctv q8_0 \
    --batch-size 2048 --ubatch-size 512 \
    --spec-type draft-mtp --spec-draft-n-max 3

# Test 5: Qwen3.6-35B MTP Q4_K_XL (speculative)
run_bench "05_baseline_qwen35b_mtp_q4kl" "$QWEN_MTP_Q4KL" "$QWEN_MMPROJ_UNSLOTH" \
    -ctk q8_0 -ctv q8_0 \
    --batch-size 2048 --ubatch-size 512 \
    --spec-type draft-mtp --spec-draft-n-max 3

echo ""
echo "====== PHASE 1 COMPLETE ======"
echo ""
