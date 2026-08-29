#!/bin/bash
# D2: WSL2-замеры llama-bench (ext4-модель), тот же конфиг что Windows
cd /root/llama.cpp/build/bin
M=/root/models/Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf
echo "=== WSL d0 (512/128, r3) ==="
./llama-bench -m "$M" -ngl 999 -fa on -t 12 -ctk q8_0 -ctv q8_0 -b 2048 -ub 512 -p 512 -n 128 -r 3 -o md
echo "=== WSL 32k (32768/128, r1) ==="
./llama-bench -m "$M" -ngl 999 -fa on -t 12 -ctk q8_0 -ctv q8_0 -b 2048 -ub 512 -p 32768 -n 128 -r 1 -o md
echo "=== WSL 131k (131072/64, r1) ==="
./llama-bench -m "$M" -ngl 999 -fa on -t 12 -ctk q8_0 -ctv q8_0 -b 2048 -ub 512 -p 131072 -n 64 -r 1 -o md
echo D2_WSL_BENCH_DONE
