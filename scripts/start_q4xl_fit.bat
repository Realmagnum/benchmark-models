@echo off
REM Qwen3.6-35B-A3B-MTP UD-Q4_K_XL (22 ГБ) — FIT-РЕЖИМ (2026-08-20, исправлен B12 2026-08-28)
REM Цифры: q4_0 KV — 54.9 t/s короткий, 48.3 @123k; q8_0 KV — 32.0 @247k
REM ВАЖНО (B12): fit-ctx ДОЛЖЕН = -c, НЕ больше! fit-ctx 262144 при -c 131072 вытесняет веса в RAM (TG 24.5 vs 54.9).
REM Для 250k: set CTX=262144 и fit-ctx автоматически = CTX (ниже).
REM ВАЖНО: НЕ задавать -ngl (конфликтует с --fit)!
REM ВАЖНО: --parallel 1 — обязателен для запросов >64k (parallel 2 делит контекст пополам)
REM Аргументы: %1 = порт (по умолчанию 8095), %2 = KV (q4_0|q8_0, по умолчанию q4_0)
set PORT=%1
if "%PORT%"=="" set PORT=8095
set KV=%2
if "%KV%"=="" set KV=q4_0
set CTX=131072
REM Для максимального контекста 250k: set CTX=262144
set FIT_CTX=%CTX%

REM CUDA 12.8 DLL обязательны
set PATH=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;%PATH%

"D:\!Projects\benchmark-models\runtime-mainline\build-cu12\bin\Release\llama-server.exe" ^
 -m "D:\LMStudio\models\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-MTP-UD-Q4_K_XL.gguf" ^
 --mmproj "D:\LMStudio\models\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\mmproj-F32.gguf" ^
 --alias local ^
 --fit on --fit-ctx %FIT_CTX% ^
 -c %CTX% -np 1 ^
 -ctk %KV% -ctv %KV% ^
 -fa on -t 12 -b 2048 -ub 512 ^
 --jinja --no-mmproj-offload ^
 --spec-type draft-mtp --spec-draft-n-min 1 --spec-draft-n-max 3 ^
 --chat-template-kwargs "{\"enable_thinking\":false}" ^
 --host 127.0.0.1 --port %PORT%
REM q8_0 KV: тот же максимум 250k (KV CPU-слоёв в RAM), TG ~ -0..+7%
REM Vision: mmproj-F32 в RAM (--no-mmproj-offload), не ест VRAM
