#!/bin/bash
set -e
export PATH=/usr/local/cuda-12.8/bin:$PATH
export CUDACXX=/usr/local/cuda-12.8/bin/nvcc
cd /root/llama.cpp
cmake -B build -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=89 -DCMAKE_BUILD_TYPE=Release -G Ninja > /tmp/cmake.log 2>&1
echo CMAKE_OK
cmake --build build -j 12 --target llama-bench llama-server > /tmp/build.log 2>&1
echo WSL_BUILD_DONE
ls -la build/bin/llama-bench build/bin/llama-server
