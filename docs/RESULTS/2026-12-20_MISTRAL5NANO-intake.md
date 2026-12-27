# MISTRAL5NANO — Mistral 5 Nano Preview (NemoChonk 95B-A7B, GSQ-RCO) на RTX 4060 Ti 16 ГБ

Дата: 2026-12-20. Статус: **partial** — intake, smoke, скорость и NIAH до 128K выполнены; MTP/vision/tool/общая quality-батарея и 256K не проверялись.

## Артефакты и стенд

- Стенд `srv-test`: Windows 11 build 26300, i5-12500 (6C/12T), RTX 4060 Ti 16 ГБ (sm_89), 64 ГБ (2×32 DDR5-6000), CUDA 12.8.93.
- Модель: `abliter8-ai/Mistral-NanoChonk-95B-A7B-GSQ-RCO`, rev `bcab1d16`, файл `Mistral-NanoChonk-95B-A7B-GSQ-RCO-mix-d200.gguf`, 51 661 810 784 B (48.11 GiB), SHA-256 `d8df7521…f1878` — совпал.
  - GSQ-RCO: routed-эксперты нативные MXFP4, dense/shared — смесь Q8_0/Q3_K/Q4_0/Q5_0; заявлено KLD 0.0188–0.0190 и top-1 94.8% против Q8-dense GGUF; цель — снизить трафик dense/shared с ~5.5 до ~3.8 ГБ/ток.
- Доп. файлы (скачаны, SHA совпали, **не тестировались**): `mtp-NemoChonk-Nano-95B-A7B-Preview-Q8_0.gguf` (3.53 ГБ, `634a6f41…69ce`, Unsloth rev `230bd636`), `mmproj-F16.gguf` (3.34 ГБ, `35d85859…76c0`).
- Runtime: `ggml-org/llama.cpp` mainline `3e09b6332076c062356d4fd3201247cb2d2b8d7d` (2026-12-19), собран **Ninja + CUDA 12.8.93** под `sm_89`; `llama-server.exe` SHA-256 `ffac37f7…92e5a`.
  - Первые попытки сборки через VS-генератор подхватили nvcc 13.2 из пользовательского `CUDA_PATH` (при явном `CMAKE_CUDA_COMPILER` в кэше) — отброшены; пригодный билд только `build-cu128-ninja`.
  - Поддержка NemoChonk: PR #35028 merged 18.12.2026; MTP PR #35052 closed 18.12; DSA/indexer-правки ещё открыты (#35176 и др.).
- Runner: `experiments/MISTRAL5NANO/tools/llama_bench.py`; шаги `steps-smoke.json`, `steps-speed.json`, `steps-32k.json`, `steps-64k.json`, `steps-128k.json`. Raw evidence: `D:/AI/evidence/benchmark-models/MISTRAL5NANO/`.

## Ключевые результаты

Общая команда (кроме отмеченного): `llama-server -m <gguf> -c <ctx> -np 1 -ngl 99 --n-cpu-moe 30 -fa on --jinja --reasoning-effort low --load-mode none -ub 2048`.

| Прогон | Контекст/токены | Prefill | Decode | Результат |
|---|---|---:|---:|---|
| `20261220-smoke-8k` (mmap default) | 22–29 | 0.9–9.6 tok/s | 1.7–3.9 tok/s | **Не использовать:** warning «tensor overrides to CPU with mmap»; эксперты читались с диска |
| `20261220-smoke-8k-loadnone` | 22–29 | 41–51 tok/s | 21.7–27.8 tok/s | 42, Париж, SSE DONE; загрузка 82.9 с; VRAM 14 525 / RSS 37 787 МиБ |
| `20261220-speed-2k-baseline` (default `-ub 512`) | 2 202 | 298.4 tok/s | 25.8 tok/s | 2K prefill растёт с батчем |
| `20261220-speed-2k-cachefit2` (`--moe-cache-fit -fitt 256`) | 2 202 | 479.2 tok/s | 21.9 tok/s | авто `--moe-cache-mib 617`, `-ub 2048`; VRAM 15 764; decode хуже |
| **`20261220-speed-2k-ub2048-r3`** (выбран: `-ub 2048` без cachefit) | 2 202 | **486.7 tok/s** | **25.6–26.9 tok/s** | 3 повтора; короткий decode 27.3–27.5; VRAM 15 063 |
| `20261220-niah-28k` | 24 746 | **658.0 tok/s** (37.6 с) | 25.6 tok/s | 3/3 кода (20/50/80%), stop, wall 39.8 с; VRAM 15 409 |
| `20261220-niah-28k` SSE | 24 731 | 670.4 tok/s (36.9 с) | 25.2 tok/s | 2/2 кода, `[DONE]`, first delta 37.0 с |
| `20261220-niah-64k` | 58 096 | **653.3 tok/s** (88.9 с) | 23.6 tok/s | 3/3 кода, stop, wall 92.1 с; VRAM 15 857 / RSS 37 933 МиБ |
| `20261220-niah-128k` | 121 896 | **151.0 tok/s** (807.5 с) | 19.5 tok/s | 3/3 кода, stop, wall 811.4 с; VRAM 15 939 / RSS 39 021 МиБ |

Загрузка сервера: 80.8–84.8 с; RSS/private после загрузки ~37–39 ГиБ RSS (private ~52 ГиБ). Все ответы при `reasoning_effort=low`; reasoning шёл в `reasoning_content`, ответ — в `content`.

## Выводы

1. **`--load-mode none` обязателен.** При mmap + `--n-cpu-moe` CPU-эксперты читаются с диска: 1.7–3.9 tok/s против 22–28 tok/s. Цена — ~48 ГиБ резидентно в RAM/VRAM (64 ГБ RAM впритык; ничего тяжёлого параллельно не запускать).
2. **Рабочая конфигурация:** `--load-mode none -ub 2048 --n-cpu-moe 30 -fa on --jinja`. `-ub 2048` дал +63% prefill на 2K (298→487) относительно дефолтных 512; `--moe-cache-fit` на этой карте выделил лишь 617 МиБ кэша экспертов и снизил decode (21.9 против 25.6–27), поэтому не используется.
3. **Скорость:** decode **22–27 tok/s** на коротком/до 28K, 23.6 на 64K, 19.5 на 128K. Prefill **~650–670 tok/s** до 64K, но на 122K падает до **151 tok/s** — цена 128K входа ~13.5 мин. Причина просадки не исследована (рост стоимости DSA indexer/attention либо иная ветка ядра).
4. **Качество/контекст:** NIAH 3/3 на 28K, 64K, 128K; SSE и обычный chat корректны; арифметика (17+25=42) и русский ответ верны. Короткие ответы на `low` сохраняют reasoning и при малом `max_tokens` могут обрезаться по длине (третий smoke, 64 ток., `content=""`, `finish=length`) — нужен больший лимит или `--no-reasoning-preserve`.
5. **Сравнение с рабочим стеком стенда:** Nano ~25 tok/s заметно медленнее Flash-Next QNS (52 tok/s @250K) и Qwen4 Swift (78–300 tok/s) и не даёт 250K-профиля; её потенциальный плюс — качество на агентных/кодовых задачах (вендорские AA 35.7 против 28.2/24.7, независимо AA 36; локально не проверялось). Для повседневного длинного контекста Qwen4/Flash-Next остаются быстрее; Nano интересна как «качественный тяжёлый агент» на 64K–128K или через API.
6. **Память:** VRAM почти вся занята (15.0–15.9 из 16.38 ГиБ), 64 ГБ RAM хватает только на модель+ОС; на 32 ГБ RAM этот квант не поедет. Более лёгкие альтернативы — Unsloth UD-Q3_K_XL (49.9 ГБ), FiskQ IQ3_S (39.6 ГБ).

## Ограничения

- Не проверялись: MTP n1 (вендор предупреждает, что на CUDA spillover медленнее), vision (mmproj), tool calling/JSON schema, повторная стабильность и конкурентность, 256K/1M.
- Только NIAH/smoke; общая quality-батарея и агентные бенчмарки не запускались; вендорские цифры на локальный GSQ-RCO квант не переносятся.
- Перегрев/частоты GPU не фиксировались (штатная политика); один прогон на точку >28K.
