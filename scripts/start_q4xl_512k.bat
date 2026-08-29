@echo off
REM Qwen3.6-35B-A3B-MTP UD-Q4_K_XL (22 ГБ) — 512k КОНТЕКСТ, 2 ПАРАЛЛЕЛЬНЫХ СЛОТА (2026-08-20)
REM Схема: -c 524288 --parallel 2 → 2 слота × 262144 (модельный лимит на слот)
REM KV q8_0 уходит в RAM (fit) — VRAM ~14.5 ГБ при любом контексте, RAM: модель 22 + KV ~9.4 ГБ
REM ВАЖНО: НЕ ставить -ngl (конфликт с --fit)!
REM ВАЖНО: один запрос не может превысить 262144 (лимит слота) — 512k = два параллельных потока
REM Аргументы: %1 = порт (по умолчанию 8095)
set PORT=%1
if "%PORT%"=="" set PORT=8095

set PATH=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;%PATH%

"D:\!Projects\benchmark-models\runtime-mainline\build-cu12\bin\Release\llama-server.exe" ^
 -m "D:\LMStudio\models\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-MTP-UD-Q4_K_XL.gguf" ^
 --mmproj "D:\LMStudio\models\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\mmproj-F32.gguf" ^
 --alias local ^
 --fit on --fit-ctx 262144 ^
 -c 524288 -np 2 ^
 -ctk q8_0 -ctv q8_0 ^
 -fa on -t 12 -b 2048 -ub 512 ^
 --jinja --no-mmproj-offload ^
 --no-kv-offload ^
 --spec-type draft-mtp --spec-draft-n-min 1 --spec-draft-n-max 3 ^
 --chat-template-kwargs "{\"enable_thinking\":false}" ^
 --host 127.0.0.1 --port %PORT%
REM Варианты:
REM   q4_0 KV: заменить -ctk/-ctv (чуть быстрее, KV 4.7 ГБ в RAM)
REM   --load-mode none: попробовать при медленной работе CPU-тензоров (mmap-предупреждение fit)
REM   Один слот 256k (без параллели): -np 1 -c 262144
