@echo off
REM Qwen3.6-35B-A3B-MTP UD-Q2_K_XL (12.3 ГБ) — 512k КОНТЕКСТ, 2 ПАРАЛЛЕЛЬНЫХ СЛОТА (2026-08-21)
REM Схема: -c 524288 --parallel 2 → 2 слота × 262144 (модельный лимит на слот)
REM ИТОГ ТЕСТА 2026-08-21 (RESULTS/2026-08-21_512k-lcp-q2xl.md):
REM   512k платит ~2-4x по PP/TG (fit-резерв KV вытесняет веса в RAM).
REM   q4_0 KV (по умолчанию): одиночный TG 30-46, параллельный 25 t/s.
REM   q8_0 KV (вариант): параллельный декод ВСЕГО 5 t/s — KV в RAM, PCIe-bound. НЕ рекомендуется!
REM   LCP-кэш работает: стабильный префикс платится 1 раз, ходы ~0.1 с префилла.
REM ВАЖНО: НЕ ставить -ngl (конфликт с --fit)!
REM ВАЖНО: один запрос не может превысить 262144 (лимит слота) — 512k = два параллельных потока
REM Аргументы: %1 = порт (по умолчанию 8095), %2 = KV (q4_0|q8_0, по умолчанию q4_0)
set PORT=%1
if "%PORT%"=="" set PORT=8095
set KV=%2
if "%KV%"=="" set KV=q4_0

set PATH=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;%PATH%

"D:\!Projects\benchmark-models\runtime-mainline\build-cu12\bin\Release\llama-server.exe" ^
 -m "D:\LMStudio\models\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf" ^
 --mmproj "D:\LMStudio\models\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\mmproj-F32.gguf" ^
 --alias local ^
 --fit on --fit-ctx 262144 ^
 -c 524288 -np 2 ^
 -ctk %KV% -ctv %KV% ^
 -fa on -t 12 -b 2048 -ub 512 ^
 --jinja --no-mmproj-offload ^
 --spec-type draft-mtp --spec-draft-n-min 1 --spec-draft-n-max 3 ^
 --chat-template-kwargs "{\"enable_thinking\":false}" ^
 --host 127.0.0.1 --port %PORT%
REM Варианты:
REM   q8_0 KV: только если критично качество KV на длинном; TG падает (см. выше)
REM   --load-mode none: попробовать при медленной работе CPU-тензоров (mmap-предупреждение fit) — TASKS B14
REM   Один слот 256k (без параллели): -np 1 -c 262144 (быстрее: TG 51-69, PP 1026)
