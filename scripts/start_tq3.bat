@echo off
REM ЭТАЛОННЫЙ ЗАПУСК (2026-08-20): mainline llama.cpp + unsloth Qwen3.6-35B-A3B-MTP UD-Q2_K_XL
REM Результаты A1-A5: MTP n3 (+35%), q4_0 KV быстрее q8_0 на mainline, book-тест пройден.
REM Для TQ3_4S (TurboQuant) по-прежнему нужен форк runtime-tq3 (mainline его не читает).
REM Аргументы: %1 = порт (по умолчанию 8095)
set PORT=%1
if "%PORT%"=="" set PORT=8095

REM ВАЖНО: PATH на CUDA 12.8 — иначе cudart/cublas 12 не найдутся (exit 127)
set PATH=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;%PATH%

"D:\!Projects\benchmark-models\runtime-mainline\build-cu12\bin\Release\llama-server.exe" ^
 -m "D:\LMStudio\models\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf" ^
 --mmproj "D:\LMStudio\models\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\mmproj-F32.gguf" ^
 --alias local ^
 -ngl 99 -c 131072 -np 1 ^
 -ctk q4_0 -ctv q4_0 -fa on ^
 --jinja --no-mmproj-offload ^
 --spec-type draft-mtp --spec-draft-n-min 1 --spec-draft-n-max 3 ^
 --chat-template-kwargs "{\"enable_thinking\":false}" ^
 --host 127.0.0.1 --port %PORT%
REM Запас VRAM ~2.3 ГБ при 128k → -c можно поднять до ~180k (q4_0 KV = 9.2 КБ/токен)
REM Для TQ3_4S: runtime-tq3\build-cu12\bin\Release\llama-server.exe + YTan2000...MTP-TQ3_4S.gguf,
REM   -ctk q8_0 -ctv q8_0 (у форка tq3_0-треллис KV тормозит) + --reasoning off
