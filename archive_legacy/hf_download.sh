#!/bin/bash
# Авторизованное скачивание unsloth MTP GGUFs через hf CLI (XET, высокий rate-limit)
# Использование: bash hf_download.sh <repo> <file> [local-dir]
REPO="$1"; FILE="$2"; DIR="${3:-/d/LMStudio/models/unsloth}"
export HF_TOKEN="$(grep -E '^HF_TOKEN=' '/c/Users/realmagnum/AppData/Local/hermes/.env' | head -1 | cut -d= -f2-)"
cd "$DIR" && hf download "$REPO" "$FILE" --local-dir ./"$(basename "$REPO")" 2>&1 | tail -3
echo "=== HF DOWNLOAD DONE: $FILE ==="
