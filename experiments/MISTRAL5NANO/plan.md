# MISTRAL5NANO — Mistral 5 Nano Preview (NemoChonk 95B-A7B) на RTX 4060 Ti 16 ГБ

Статус: partial (обновлён 2026-12-20; intake, smoke, скорость и NIAH до 128K выполнены, см. отчёт). Вопрос: пригоден ли Mistral 5 Nano Preview (95.2B total / 6.7B active, 1M контекст) в динамическом кванте GSQ-RCO на RTX 4060 Ti 16 ГБ + 64 ГБ DDR5-6000, и какой профиль даёт лучший баланс «полезный контекст — decode/prefill — качество» на одной GPU.

## Гипотезы

1. GSQ-RCO `mix-d200` (51.66 ГБ, нативные MXFP4 routed-эксперты, dense/shared Q3–Q8) на 64 ГБ RAM + 16 ГБ VRAM работает со spillover экспертов в RAM (аналог Flash-Next QNS), с decode ~25–35 tok/s и prefill в сотни tok/s.
2. Сжатие dense/shared с 5.5 до ~3.8 ГБ/ток даёт измеримый прирост decode относительно «Q8_0 dense» GGUF (MC Fidelity / localdadmin Q8_0-MXFP4) при малой потере качества (KLD ~0.019, top-1 ~94.8%).
3. Основной выигрыш Nano — агентно-кодовые задачи (Terminal-Bench 4.1 32.8, AutomationBench 70.2); знания (Omniscience 19.7, HLE 24.6) слабее Qwen4/Flash-Next.
4. Главный риск на стенде — нестабильность day-2 поддержки NemoChonk в llama.cpp (mainline PR #35028 merged 18.12; MTP #35052 closed; DSA/indexer fixes открыты) и длинный контекст на CUDA sm_89.

## Артефакты

| Роль | Источник | Файл / размер | SHA-256 |
|---|---|---|---|
| Target | `abliter8-ai/Mistral-NanoChonk-95B-A7B-GSQ-RCO` rev `bcab1d16` | `Mistral-NanoChonk-95B-A7B-GSQ-RCO-mix-d200.gguf`, 51 661 810 784 B (48.11 GiB) | `d8df75214ddeac0f3d8e886e439b030942035f7273df72b2ecde80cea82f1878` |
| MTP draft (опционально) | `unsloth/NemoChonk-Nano-95B-A7B-Preview-GGUF` rev `230bd636` | `mtp-NemoChonk-Nano-95B-A7B-Preview-Q8_0.gguf`, 3 530 492 736 B | `634a6f417421b99bc16e02e1844e55b352406de3adbbd84e4df6fbb536ba69ce` |
| Vision (опционально) | `unsloth/NemoChonk-Nano-95B-A7B-Preview-GGUF` rev `230bd636` | `mmproj-F16.gguf`, 3 339 516 384 B | `35d858593cc3a0e5a235e830a02a1aa01956e7f9ffc515475902eef2ae8776c0` |
| Runtime | `ggml-org/llama.cpp` mainline | commit `3e09b6332076c062356d4fd3201247cb2d2b8d7d` (2026-12-19), CUDA 12.8, `CMAKE_CUDA_ARCHITECTURES=89`, build `D:/AI/projects/llamacpp-nemochonk/build-cu128` | фиксируется в manifest.json |

Все веса — `F:/_AI/models/Mistral-NanoChonk-95B-A7B-GSQ-RCO/`. Скачивание: `experiments/SWIFTQWEN4/download.py` (24 воркера), лог `D:/AI/evidence/benchmark-models/MISTRAL5NANO/intake/download-gsq-rco.log`; SHA-256 проверяется загрузчиком до переименования `.part`.

## Рассмотренные динамические кванты (2026-12-20)

| Репозиторий / файл | Размер | Заявленное качество | Примечание |
|---|---:|---|---|
| **abliter8-ai GSQ-RCO mix-d200** (выбран) | 51.66 ГБ | KLD 0.0188–0.0190, top-1 94.8% vs Q8 dense | +29–35% decode за счёт dense/shared; 35.0 tok/s на RTX 5070 Ti 16 ГБ + RAM spillover (vendor) |
| Unsloth UD-Q4_K_XL | 53.38 ГБ (2 шарда) | top-1 98.28%, KLD 0.0016 | нативные MXFP4 эксперты, recommended для 64 ГБ; MTP + mmproj отдельно |
| Unsloth UD-Q3_K_XL | 49.91 ГБ | top-1 96.28%, KLD 0.0081 | альтернатива при нехватке места |
| Unsloth UD-Q2_K_XL / UD-IQ3_XXS / UD-IQ2_XXS | 38.33 / 41.40 / 26.76 ГБ | 91.27% / 92.19% / 81.84% | 2-битные, качество падает; для 32 ГБ/экспериментов |
| FiskQ Q4_K_XL (0xref) | 48.12 ГБ | 5-domain mean KLD 0.02547, reasoning top-1 96.07% | Fisher-Knapsack; quality recovery KL; мало независимых замеров |
| danil-van MC Compact / Fidelity | 48.79 / 55.17 ГБ | top-1 96.0% / 98.4%, KLD 0.0128 / 0.0024 | MC-квант, без заявленного ускорения |
| localdadmin Q8_0-MXFP4 | 53.41 ГБ | top-1 97.686%, KLD 0.001768 | «Q8 dense» контроль для GSQ-RCO |
| keptn KTQ | 54.69 ГБ | нет данных | Rad/KTQ, требует проверки runtime |

## Runtime и ключевые особенности

- llama.cpp mainline: PR #35028 (NemoChonk Nano/Flash, conversion, mtmd vision) **merged 2026-12-18**; PR #35052 (built-in MTP) closed 18.12; PR #35025 (recurrent replay) closed без merge; открыты #35176 (indexer_top_k as n_kv_max), #35165 (tensor parallel), #35129 (ROCm flash-attn bug), #35232 (CUDA wide sparse kernel sm_86). Поддержка DSA sparse attention / 1M контекста на CUDA sm_89 не подтверждена — проверять на 2K/32K и лестнице до 128K–256K только после smoke.
- GSQ-RCO README: `GGML_CUDA_MMQ_PREC=q8` обязателен на Blackwell (GB10/RTX 50) из-за дефолтных 4-битных MXFP4-активаций; на Ada sm_89 проверить оба режима.
- Спавн/spillover: `-ngl 99 --n-cpu-moe 29..30 -fa on -c 8192..32768` (по README для 16 ГБ карт), KV q8_0; на 64 ГБ RAM 51.66 ГБ весов впритык — следить за RAM peak/swap, `--no-mmap`/`--load-mode` проверить после первого smoke.
- MTP: по README авторов на CUDA spillover MTP медленнее plain (29.3/26.4 vs 35.0 tok/s на 5070 Ti) — включать только после базового замера (--spec-type draft-mtp, n-max 1).
- Сэмплинг Mistral: temperature=1.0, top_p=1.0, min_p=0.005; reasoning_effort low|high|max (default high). Для speed/retrieval — greedy temperature 0 отдельно (как в прошлых тестах), отметить отличие от рекомендованного.

## Гейты

1. **Intake:** оба файла скачаны, SHA-256 совпали; runtime exe SHA-256 и `--version` зафиксированы.
2. **Compatibility smoke:** загрузка, 32K, greedy, `[DONE]`, корректный ответ; tool/SSE отдельно. Ошибка загрузки/формата — стоп.
3. **Performance:** короткий decode (3 повтора, медиана), prefill на 1K/32K, cold load, VRAM/RAM peak; сравнить GSQ-RCO с Q8 dense контролем и с текущими профилями (Qwen4 Swift IQ3_XXS, Flash-Next QNS S-small, Inkling-2-Mini IQ3_S).
4. **Context ladder:** 32K → 64K → 128K → 256K, реальные prompt tokens и NIAH/retrieval; 256K подтверждать только полным ответом.
5. **Quality:** короткий smoke (арифметика/JSON/tool/русский), если доступно — сверка с вендорскими AA-цифрами не переносится на квант; полные агентские батареи — только после гейтов 1–4.

## Матрица (первый проход)

| # | Контекст | MTP | Вход | Цель |
|---|---|---|---|---|
| 1 | 8K | off | 64 | smoke, формат, SSE |
| 2 | 32K | off | 2K | базовый decode/prefill, RAM/VRAM |
| 3 | 32K/64K/128K | off | 2K/32K/126K | лестница, retrieval |
| 4 | 32K | n1 | 2K | MTP A/B (если CUDA-путь поддерживает) |
| 5 | 32K | off | 2K | vision (mmproj), tool, JSON schema |

## Evidence

`D:/AI/evidence/benchmark-models/MISTRAL5NANO/<run-id>/`: manifest.json, команды, логи llama-server, request/response, timings, nvidia-smi samples, summary.json.

## Ограничения

- Вендорские бенчмарки (35.7 AA, TB 4.1 32.8) не переносятся на локальный квант; сравнение качества — только smoke/retrieval.
- Скорость GSQ-RCO на RTX 5070 Ti 16 ГБ не равна 4060 Ti: другая память/CPU; ожидать нижнюю границу.
- 64 ГБ RAM: 48.11 GiB весов + KV/OS — край; при нехватке RAM — перейти на UD-Q3_K_XL (49.91 ГБ) или FiskQ IQ3_S (39.61 ГБ).
