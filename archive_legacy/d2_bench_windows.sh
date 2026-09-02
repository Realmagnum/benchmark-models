#!/bin/bash
# D2: Windows-замеры llama-bench (эталон, NTFS-модель)
cd /d/!Projects/benchmark-models/src-llama/llama.cpp/build-cu12/bin
M="D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf"
echo "=== WIN d0 (512/128, r3) ==="
./llama-bench.exe -m "$M" -ngl 999 -fa on -t 12 -ctk q8_0 -ctv q8_0 -b 2048 -ub 512 -p 512 -n 128 -r 3 -o md
echo "=== WIN 32k (32768/128, r1) ==="
./llama-bench.exe -m "$M" -ngl 999 -fa on -t 12 -ctk q8_0 -ctv q8_0 -b 2048 -ub 512 -p 32768 -n 128 -r 1 -o md
echo "=== WIN 131k (131072/64, r1) ==="
./llama-bench.exe -m "$M" -ngl 999 -fa on -t 12 -ctk q8_0 -ctv q8_0 -b 2048 -ub 512 -p 131072 -n 64 -r 1 -o md
echo D2_WINDOWS_BENCH_DONE
