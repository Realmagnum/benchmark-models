#!/bin/bash
# ============================================================
# RTX 4060 Ti 16GB — Realistic Benchmark
# Problem: 35B Q4 models = 20GB, can't fit in 16GB
# Strategy: Test partial offload + smaller models at 262K
# ============================================================
set -o pipefail

BIN="/run/media/realmagnum/Data/Ubuntu/llama.cpp/build/bin/llama-bench"
MODELS="/run/media/realmagnum/Data/Ubuntu/models"
RESULTS="/run/media/realmagnum/Data/Ubuntu/benchmark/results"
LOG="/run/media/realmagnum/Data/Ubuntu/benchmark/benchmark.log"
mkdir -p "$RESULTS"

# Model paths
QWEN_Q4KM="$MODELS/lmstudio-community/Qwen3.6-35B-A3B-GGUF/Qwen3.6-35B-A3B-Q4_K_M.gguf"
QWEN_Q3KL="$MODELS/unsloth/Qwen3.6-35B-A3B-GGUF/Qwen3.6-35B-A3B-UD-Q3_K_XL.gguf"
GEMMA_Q4KL="$MODELS/unsloth/gemma-4-12B-it-qat-GGUF/gemma-4-12B-it-qat-UD-Q4_K_XL.gguf"
GEMMA_MTP="$MODELS/unsloth/gemma-4-12B-it-qat-GGUF/gemma-4-12B-it-F16-MTP.gguf"
GIGA="$MODELS/ai-sage/GigaChat3.1-10B-A1.8B-GGUF/GigaChat3.1-10B-A1.8B-q4_K_M.gguf"
GPT20B="$MODELS/lmstudio-community/gpt-oss-20b-GGUF/gpt-oss-20b-MXFP4.gguf"

CSV="$RESULTS/all_results.csv"
echo "test_id,name,model,ngl,batch,ubatch,cache_k,cache_v,pp_tps,tg_tps,status" > "$CSV"

TEST_ID=0

run_test() {
    local name="$1"
    local model="$2"
    shift 2
    local args="$@"

    TEST_ID=$((TEST_ID + 1))
    echo "" | tee -a "$LOG"
    echo "[$TEST_ID] $name" | tee -a "$LOG"
    echo "  Model: $(basename $model .gguf)" | tee -a "$LOG"

    local outfile="$RESULTS/test_${TEST_ID}.txt"
    local status="OK"
    local pp="0" tg="0"

    if timeout 600 $BIN -m "$model" $args --output md 2>&1 | tee "$outfile" | tee -a "$LOG"; then
        pp=$(grep -oP 'pp512\s*\|\s*\K[\d.]+' "$outfile" | tail -1)
        tg=$(grep -oP 'tg128\s*\|\s*\K[\d.]+' "$outfile" | tail -1)
        [ -z "$pp" ] && pp="0"
        [ -z "$tg" ] && tg="0"
    else
        status="FAIL"
    fi

    local ngl=$(echo "$args" | grep -oP 'n-gpu-layers \K\d+' || echo "99")
    local batch=$(echo "$args" | grep -oP 'batch-size \K\d+' || echo "2048")
    local ubatch=$(echo "$args" | grep -oP 'ubatch-size \K\d+' || echo "512")
    local ctk=$(echo "$args" | grep -oP 'cache-type-k \K\S+' || echo "f16")

    echo "$TEST_ID,$(echo $name | tr ' ' '_'),$(basename $model .gguf),$ngl,$batch,$ubatch,$ctk,$ctk,$pp,$tg,$status" >> "$CSV"

    echo "  >>> RESULT: pp=$pp t/s, tg=$tg t/s, status=$status" | tee -a "$LOG"
    sleep 3
}

echo "========================================================" | tee "$LOG"
echo "RTX 4060 Ti 16GB — Realistic Benchmark Suite" | tee -a "$LOG"
echo "Started: $(date)" | tee -a "$LOG"
echo "GPU: $(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader)" | tee -a "$LOG"
echo "VRAM: 16GB — 35B Q4 models (20GB) won't fit fully" | tee -a "$LOG"
echo "========================================================" | tee -a "$LOG"

# ============================================================
# PHASE 1: Gemma-4-12B (6.3GB) — Fits easily, test full ctx
# ============================================================
echo "" | tee -a "$LOG"
echo "====== PHASE 1: Gemma-4-12B (6.3GB, fits 16GB VRAM) ======" | tee -a "$LOG"

run_test "Gemma12B p512 n128 q80" "$GEMMA_Q4KL" \
    -ngl 99 -fa on -t $(nproc) \
    -ctk q8_0 -ctv q8_0 \
    -b 2048 -ub 512 \
    -p 512 -n 128 -r 2

run_test "Gemma12B p4096 n128 q80" "$GEMMA_Q4KL" \
    -ngl 99 -fa on -t $(nproc) \
    -ctk q8_0 -ctv q8_0 \
    -b 2048 -ub 512 \
    -p 4096 -n 128 -r 2

run_test "Gemma12B p32768 n128 q80" "$GEMMA_Q4KL" \
    -ngl 99 -fa on -t $(nproc) \
    -ctk q8_0 -ctv q8_0 \
    -b 4096 -ub 1024 \
    -p 32768 -n 128 -r 1

run_test "Gemma12B p65536 n128 q40" "$GEMMA_Q4KL" \
    -ngl 99 -fa on -t $(nproc) \
    -ctk q4_0 -ctv q4_0 \
    -b 4096 -ub 1024 \
    -p 65536 -n 128 -r 1

run_test "Gemma12B p131072 n128 q40" "$GEMMA_Q4KL" \
    -ngl 99 -fa on -t $(nproc) \
    -ctk q4_0 -ctv q4_0 \
    -b 4096 -ub 1024 \
    -p 131072 -n 128 -r 1

# Try 262K with aggressive KV compression
run_test "Gemma12B p262144 n128 q40" "$GEMMA_Q4KL" \
    -ngl 99 -fa on -t $(nproc) \
    -ctk q4_0 -ctv q4_0 \
    -b 4096 -ub 1024 \
    -p 262144 -n 128 -r 1

# With MTP speculative
run_test "Gemma12B MTP p512 n128 q80" "$GEMMA_Q4KL" \
    -ngl 99 -fa on -t $(nproc) \
    -ctk q8_0 -ctv q8_0 \
    -b 2048 -ub 512 \
    --spec-type draft-mtp --spec-draft-n-max 3 \
    --model-draft "$GEMMA_MTP" \
    -p 512 -n 128 -r 2

# ============================================================
# PHASE 2: GigaChat 10B (6.1GB) — Small, test full ctx
# ============================================================
echo "" | tee -a "$LOG"
echo "====== PHASE 2: GigaChat3.1-10B (6.1GB) ======" | tee -a "$LOG"

run_test "GigaChat10B p512 n128 q80" "$GIGA" \
    -ngl 99 -fa on -t $(nproc) \
    -ctk q8_0 -ctv q8_0 \
    -b 2048 -ub 512 \
    -p 512 -n 128 -r 2

run_test "GigaChat10B p65536 n128 q40" "$GIGA" \
    -ngl 99 -fa on -t $(nproc) \
    -ctk q4_0 -ctv q4_0 \
    -b 4096 -ub 1024 \
    -p 65536 -n 128 -r 1

# ============================================================
# PHASE 3: gpt-oss-20B (12GB) — Tight fit
# ============================================================
echo "" | tee -a "$LOG"
echo "====== PHASE 3: gpt-oss-20B (12GB) ======" | tee -a "$LOG"

run_test "gpt20B p512 n128 q40" "$GPT20B" \
    -ngl 99 -fa on -t $(nproc) \
    -ctk q4_0 -ctv q4_0 \
    -b 2048 -ub 512 \
    -p 512 -n 128 -r 2

run_test "gpt20B p512 n128 ngl60" "$GPT20B" \
    -ngl 60 -fa on -t $(nproc) \
    -ctk q4_0 -ctv q4_0 \
    -b 2048 -ub 512 \
    -p 512 -n 128 -r 2

# ============================================================
# PHASE 4: Qwen35B — Partial offload strategy
# ============================================================
echo "" | tee -a "$LOG"
echo "====== PHASE 4: Qwen35B Q3_K_XL (16GB) — partial offload ======" | tee -a "$LOG"

# Try different ngl values to find sweet spot
for NGL in 20 30 40 50; do
    run_test "Qwen35B Q3 ngl=$NGL q40 p512" "$QWEN_Q3KL" \
        -ngl $NGL -fa on -t $(nproc) \
        -ctk q4_0 -ctv q4_0 \
        -b 2048 -ub 512 \
        -p 512 -n 128 -r 1
done

# Try Q4_K_M with very low ngl
for NGL in 10 20 30; do
    run_test "Qwen35B Q4 ngl=$NGL q40 p512" "$QWEN_Q4KM" \
        -ngl $NGL -fa on -t $(nproc) \
        -ctk q4_0 -ctv q4_0 \
        -b 2048 -ub 512 \
        -p 512 -n 128 -r 1
done

# ============================================================
# PHASE 5: Gemma12B — Optimization sweep
# ============================================================
echo "" | tee -a "$LOG"
echo "====== PHASE 5: Gemma12B Optimization ======" | tee -a "$LOG"

# Batch size sweep
for BATCH in 512 1024 2048 4096; do
    for UBATCH in 128 256 512 1024; do
        run_test "Gemma b=$BATCH ub=$UBATCH" "$GEMMA_Q4KL" \
            -ngl 99 -fa on -t $(nproc) \
            -ctk q8_0 -ctv q8_0 \
            -b $BATCH -ub $UBATCH \
            -p 4096 -n 128 -r 1
    done
done

# Cache type sweep
for CTK in f16 q8_0 q5_1 q5_0 q4_1 q4_0; do
    run_test "Gemma ctk=$CTK p4096" "$GEMMA_Q4KL" \
        -ngl 99 -fa on -t $(nproc) \
        -ctk $CTK -ctv $CTK \
        -b 2048 -ub 512 \
        -p 4096 -n 128 -r 1
done

# Flags test
run_test "Gemma no-mmap" "$GEMMA_Q4KL" \
    -ngl 99 -fa on -t $(nproc) \
    -ctk q8_0 -ctv q8_0 \
    -b 2048 -ub 512 \
    --mmap 0 \
    -p 4096 -n 128 -r 1

run_test "Gemma no-host" "$GEMMA_Q4KL" \
    -ngl 99 -fa on -t $(nproc) \
    -ctk q8_0 -ctv q8_0 \
    -b 2048 -ub 512 \
    --no-host 1 \
    -p 4096 -n 128 -r 1

# ============================================================
# PHASE 6: Large context with Gemma12B
# ============================================================
echo "" | tee -a "$LOG"
echo "====== PHASE 6: Gemma12B Large Context ======" | tee -a "$LOG"

for CTX_P in 32768 65536 131072 262144; do
    for CTK in q8_0 q4_0; do
        run_test "Gemma p=$CTX_P ctk=$CTK" "$GEMMA_Q4KL" \
            -ngl 99 -fa on -t $(nproc) \
            -ctk $CTK -ctv $CTK \
            -b 4096 -ub 1024 \
            -p $CTX_P -n 128 -r 1
    done
done

echo "" | tee -a "$LOG"
echo "========================================================" | tee -a "$LOG"
echo "BENCHMARK COMPLETE: $(date)" | tee -a "$LOG"
echo "Results: $CSV" | tee -a "$LOG"
echo "========================================================" | tee -a "$LOG"
