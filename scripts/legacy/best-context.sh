#!/bin/bash
# Ornith-1.0-35B IQ2_M — CONTEXT KING (87 t/s @ 262K!)
# First model to do 262K context on RTX 4060 Ti 16GB
# MoE 35B, Qwen3.5 architecture, multimodal
/run/media/realmagnum/Data/Ubuntu/llama.cpp/build/bin/llama-server \
  -m /run/media/realmagnum/Data/Ubuntu/models/bartowski/Ornith-1.0-35B-GGUF/deepreinforce-ai_Ornith-1.0-35B-IQ2_M.gguf \
  -ngl 99 -fa on -t 12 \
  -ctk q4_0 -ctv q4_0 \
  -b 4096 -ub 1024 \
  --host 0.0.0.0 --port 11200
