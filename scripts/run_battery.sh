#!/bin/bash
# Базовый набор тестов против запущенного сервера llama.cpp
# Использование: bash run_battery.sh <base_url> [имя_модели]
URL="${1:-http://127.0.0.1:8095}"
NAME="${2:-model}"
cd "$(dirname "$0")"

echo "===== $NAME — базовый набор тестов ====="
echo "--- HEALTH ---"
curl -s -m 10 "$URL/health"; echo
echo "--- VRAM ---"
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader 2>/dev/null

echo "--- QA (10 вопросов) ---"
python test_qa.py "$URL/v1" 2>&1 | tail -3

echo "--- SPEED (PP/TG короткий) ---"
python test_speed.py "$URL" 2>&1

echo "--- TOOLS ---"
python test_tools.py "$URL/v1" 2>&1

echo "--- VISION (если mmproj; иначе ожидаемая ошибка 500) ---"
python test_vision.py "$URL/v1" test_ocr.png 2>&1 | head -4

echo "--- CACHE (LCP-reuse, первые строки) ---"
python test_cache.py "$URL" 2>&1 | head -14

echo "===== ГОТОВО: заполните отчёт по templates/model-report.md ====="
