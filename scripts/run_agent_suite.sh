#!/bin/bash

# Настройка окружения для CUDA 12.8
export PATH="/c/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.8/bin:$PATH"
export PYTHONIOENCODING=utf-8

MODELS=(
    "D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf"
    "D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/Qwen3.6-35B-A3B-MTP-UD-Q3_K_XL.gguf"
    "D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/Qwen3.6-35B-A3B-MTP-UD-Q4_K_XL.gguf"
    "D:/LMStudio/models/unsloth/gemma-4-12B-it-qat-GGUF/gemma-4-12B-it-qat-UD-Q4_K_XL.gguf"
    "D:/LMStudio/models/yuxinlu1/gemma-4-12B-agentic-fable5-composer2.5-v2-3.5x-tau2-GGUF/gemma4-v2-Q6_K.gguf"
)

# Агентский профиль: 2 потока (np=2), суммарно 256K контекст, умное расщепление памяти (--fit on), кэш в Q4
AGENT_CTX="262144"
AGENT_NP="2"
EXTRA_ARGS="-ctk q4_0 -ctv q4_0 --spec-type draft-mtp --spec-draft-n-max 3"

echo "=========================================================="
echo " ЗАПУСК АГЕНТСКОГО БЕНЧМАРКА (Mainline 2x256K Strategy) "
echo "=========================================================="

for model in "${MODELS[@]}"; do
    if [ ! -f "$model" ]; then
        echo "ПРОПУСК: Файл $model не найден."
        continue
    fi
    echo ""
    echo "=========================================================="
    echo " ТЕСТИРУЕМ: $(basename $model)"
    echo " Режим: Контекст=$AGENT_CTX, Потоков=$AGENT_NP, Fit=ON, MTP=ON, Cache=q4_0"
    echo "=========================================================="
    
    python D:/!Projects/benchmark-models/scripts/evaluate_model.py \
        --model "$model" \
        --ctx "$AGENT_CTX" \
        --np "$AGENT_NP" \
        --fit \
        --extra-args "$EXTRA_ARGS"
    
    echo "Охлаждение 5 сек..."
    sleep 5
done

echo "ВСЕ ТЕСТЫ ЗАВЕРШЕНЫ."
