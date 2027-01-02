# Индекс результатов

Сырые логи и результаты в `scripts/*.log|json|jsonl` и `downloads/*.log` с 2026-12-26 не отслеживаются Git. Их канонические копии лежат в `D:\AI\evidence\benchmark-models\legacy-tracked\<исходный путь>` (сверка по SHA-256 — в `MANIFEST.json` там же); на стенде файлы остались на прежних местах, поэтому ссылки в датированных отчётах там работают. В этом индексе такие файлы записаны как `legacy-tracked/…`.

[Карта проекта](../../README.md) · [Очередь и планы](../TASKS.md) · [Выводы](../FINDINGS.md) · [Методика](../METHODOLOGY.md)

Rolling index актуализирован 2026-12-26. Это навигация, а не автоматическая валидация каждого результата: название и наличие отчёта не доказывают успешность всех этапов. Даты в именах — даты отчётов, не гарантия актуальности профиля. Границы, источники и завершённые этапы указаны в самом отчёте; raw evidence размещается вне Git по [единому workflow](../EXPERIMENT_WORKFLOW.md).

## С чего начать

- [Tundra Ada AutoResearch, 2026-12-31 — 2027-01-01](../../tundra-rnd/EXPERIMENTS.md) — аудит 38 логов и 102 ответов, 131K recall, IQ4_XS и таблицы AD106 (#54), контрольная сборка Ampere, резидентность в #79, [сверка v0.3.1](../../tundra-rnd/RESEARCH.md) и [Windows CI / bisect](../../tundra-rnd/evidence/integration-c45443fc4.json).

- [QWEN4-UD-Q4_K_XL (Dynamic v3.5) на Tundra v0.2.0 sm89 (2026-12-29)](2026-12-29_QWEN4-UD-Q4_K_XL-v35-tundra.md). 23,37 GiB шард 1 + 10,73 GiB PLE; 4 624/10 240 экспертов в VRAM (hit rate 93,4–96,9%), остальные 5 616 в RAM; 180K–240K 82,2–82,3 tok/s и 2 325–2 722 tok/s prefill, чистая генерация 8K 82,6 tok/s, агентский lookup 205–249 tok/s, r1–r6 5/6.
- [MISTRAL5NANO — Mistral 5 Nano Preview (NemoChonk 95B-A7B, GSQ-RCO) на RTX 4060 Ti (partial, 2026-12-20)](2026-12-20_MISTRAL5NANO-intake.md). 51.66 ГБ GSQ-RCO; `--load-mode none -ub 2048 --n-cpu-moe 30`; decode 22–27 tok/s, prefill 650–670 до 64K и 151 на 122K; NIAH 3/3 до 128K; VRAM ≤15.9 ГиБ.
- [QWEN4IQ4 — первичный запуск и 250K retrieval (partial)](2026-12-05_QWEN4IQ4-intake.md).
- [GIGACHAT4 — GigaChat 4 37B-A4B Q4_K_M на RustingStrata v1.8.0: скорость и контекст (partial, 2026-12-09)](2026-12-09_GIGACHAT4-engine-context.md). Decode 32–37 tok/s до 18K и 23–29 на 32K; cold prefill 350–470 tok/s. Llama.cpp-контроль, MTP, quality suite и reasoning не измерены.
- [SWIFTQWEN4 — Tundra v0.1.0 против Strata: MTP4, DFlash2 и повторное чтение 247K на RTX 4060 Ti (2026-12-27)](2026-12-27_SWIFTQWEN4-tundra.md).
- [SWIFTQWEN4 — Swift-Qwen4-35B-A3B против базы: 247K, MTP 7 Dec, quality (2026-12-14)](2026-12-14_SWIFTQWEN4-swift-first.md).
- [BETELGEUSE — сборка v0.10.1 на Windows/SM89 и сравнение с Qwen4-профилями llama-swap (2026-12-16)](2026-12-16_BETELGEUSE-qwen4-windows-sm89.md).
- [V1004X — инструкция по развёртыванию и оптимизации лучшего Qwen4-профиля (alesha-main + DFlash2 + shadow) на 4× V100 + 512 ГБ RAM (2026-12-16)](../V1004X-DEPLOY.md) — план для агента: сборка sm_70/CUDA 12, адаптация профиля, что помогло/навредило на 4060 Ti, гипотезы и ворота валидации; замеров на V100 пока нет.

- [Историческая Linux-панель llama.cpp, 2026-07-08](2026-07-08_llamacpp-16gb-panel.md) — 16 ГБ / RTX 4060 Ti, `--fit on` и 262K; старый раннер, несовместим с текущими matched-замерами.
- [ORBITLM — движки, кванты и предел контекста](2026-11-26_ORBITLM-engines-quants-context.md). vLLM FP8 держит 26 624 токена, llama.cpp с квантованным KV — 32K нативно и 44K с yarn. MATH-500 50 задач: FP8 60.0%, Q8_0 58.0%, Q4_K_M 44.0% при 56% обрезаний по лимиту.
- [INKLING2 — IQ3_S на 4060 Ti 16 GB: контекст против скорости](2026-11-29_INKLING2-iq3s-16gb.md). Подтверждено 261 565 токенов с NIAH; sweet spot 131K при 45.6 tok/s, DSpark даёт 1.64× на коротком. Движок `maya-ik2`, не llama.cpp.


- [FLASHNEXT31 — оптимизация именно Unsloth UD-IQ3_XXS](2026-11-07_FLASHNEXT31-unsloth-optimization.md). 51 измеренный запуск отбора, длинные повторы и часовая нагрузка завершены.
- [FLASHNEXT31 — краткая карточка рабочего профиля](2026-11-07_FLASHNEXT31-working-profile.md). Один слот с CPU vision и mix-r1, проверка 250K и разница между budget35 и budget40.

- [FLASHNEXT31 — сравнение четырёх Strata профилей на 250K](2026-11-07_FLASHNEXT31-strata-250k.md). QNS S-small лидирует по генерации, ISTA по TTFT. У S-small подтверждены два свежих входа по 253697 токенов.

- [C26 — Sage APEX-I MiniPlus: intake](2026-10-26_c26-sage-apex-intake.md) — замерены [150K/192K](2026-10-28_c26-sage-long-context.md) (decode 35.3/32.1 t/s) и [256K](2026-10-28_c26-sage-256k-stability.md) (20.8-часовая нагрузка 6/6, retrieval exact, TG 24.7–25.5 t/s); полная quality/agent battery открыта.

- [Миграция хранилища в D:\AI: первая волна](2026-10-22_ai-storage-migration.md) — 407 проверенных hardlink-путей, новый реестр, smoke пяти GPU-профилей; весь план ещё in-progress.

- Mirai: C21/C22 — Lookup и контекст; их скорость на коротком копировании не переносить на новый код. [Треки C24](../TASKS-MIRAI-SPEED-60TPS-TRACKS.md) уточняют методические ограничения. C24 в этом каталоге — описание выбранного двухслотового профиля, отдельное от плана треков с тем же ID.
- Qwen DFlash: A10/A11 и сравнение Q3 → C18. C18 сохраняет DFlash n4 основным режимом длинного контекста для проверенного Q3 target; DFlash2 — эксперимент.
- KV/память: сравнения 2026-08-20 и переснятая лесенка 2026-08-21; условия модели, runtime и GPU clock обязательны.
- Новое A/B: открыть план из TASKS, затем соответствующие отчёты и runner. Отсутствие отчёта о выполнении не заменять планом.

## Mirai и HyperQwen

Новый референс: [Flash-Next QNS S/S-small для скорости и длинного контекста](2026-10-20_flash-next-qns-reference.md) — исследование источников, кандидаты 128K/256K и порядок A/B; локальный QNS-инференс не выполнялся.

| Документ / эксперимент | Тип и границы | Доступные runner / raw evidence |
|---|---|---|
| [Mirai S: аудит профиля и DFlash2](2026-10-13_mirai-s-audit-and-validation.md) | Аудит C19–C25, текущая capacity/performance матрица и повтор DFlash2; PASS и незавершённые точки разделены | [Протокол](../TASKS-MIRAI-VALIDATION-2026-10-13.md); [runner](../../scripts/mirai_validation_20261013.py); [DFlash2 runner](../../scripts/mirai_dflash2_20261013.py); raw evidence: `D:\AI\evidence\benchmark-models\mirai-s-20261013\` |
| [Архитектура и развертывание 2-слотовой конфигурации Mirai-S (256K Unified Tiered KV)](2026-10-12_c24-mirai-s-2slots-256k-unified.md) | Описание профиля; аргументы сверены, нагрузка не подтверждена | Источники и условия — в отчёте |
| [Отчёт C23: Оптимизация инференса Mirai-S 27B на контекстах 100k-262k (RTX 4060 Ti 16 GB)](2026-10-12_c23-mirai-s-hybrid-optimization-262k.md) | Датированный отчёт; границы и проверка — в тексте | Источники и условия — в отчёте |
| [C25 — A/B-тест speculative decoding для Mirai-S на mirai-s-ada](2026-10-08_c25-mirai-s-ada-speculative-tuning.md) | Датированный отчёт; границы и проверка — в тексте | Источники и условия — в отчёте |
| [Архитектура разгона Qwen3.8-27B до 370 t/s на потребительских GPU](2026-10-06_hyperqwen_370ts_mechanics.md) | Датированный отчёт; границы и проверка — в тексте | Источники и условия — в отчёте |
| [Отчёт C22: Mirai-S Qwen3.8-27B — Лестница контекста 32k, 64k, 128k, 170k на RTX 4060 Ti 16 GB](2026-10-06_c22-mirai-s-context-ladder.md) | Отчёт; ограничение: скорость копирования/короткая генерация, см. треки C24 | [bench_context_ladder.py](../../scripts/bench_context_ladder.py); `legacy-tracked/scripts/bench_context_ladder.json` |
| [Отчёт C21: Mirai S Qwen3.8-27B — A/B матрица Baseline vs Native MTP vs Prompt Lookup на RTX 4060 Ti 16 GB](2026-10-05_c21-mirai-s-lookup-ab.md) | Отчёт; ограничение: скорость копирования/короткая генерация, см. треки C24 | [c21_mirai_ab_full.py](../../scripts/c21_mirai_ab_full.py); `legacy-tracked/scripts/c21_mirai_full_results.json` |

## Спекуляция и рантаймы

| Документ / эксперимент | Тип и границы | Доступные runner / raw evidence |
|---|---|---|
| [C18 — DFlash2 против DFlash на Qwen3.6-35B-A3B UD-Q3_K_XL](2026-09-30_c18-dflash2-vs-dflash.md) | A/B отчёт; DFlash2 отклонён для default long-context профиля | [c18_dflash2_vs_dflash.py](../../scripts/c18_dflash2_vs_dflash.py); `legacy-tracked/scripts/c18_dflash2_vs_dflash_results.json` |
| [C17 — TQ-APEX3 conversion preflight](2026-09-30_c17-tqapex3-preflight.md) | Только preflight; conversion/inference не выполнены, blocker — `tq3_native` import path | Условия возобновления и границы — в отчёте |
| [C16 — localweights IQ4_XS + Q8nextn](2026-09-29_c16-localweights-iq4xs.md) | Завершённый эксперимент; границы — в отчёте | `legacy-tracked/scripts/c16_speed_matrix_50f068f.json`; `legacy-tracked/scripts/c16_context_ladder_labirint.json` |
| [C15 — SC117 APEX-I-Compact: native MTP vs DFlash](2026-09-30_c15-sc117-apex-mtp.md) | Завершён; native MTP прошёл long-context/coding критерии, DFlash не прошёл заданный TG порог | Evidence и точные критерии — в отчёте |
| [Qwen3.6 UD-Q3_K_XL: MTP n3 vs DFlash n4](2026-09-18_q3-mtp-vs-dflash.md) | Датированный отчёт; границы и проверка — в тексте | `legacy-tracked/scripts/a11_q3_mtp_n3_results.json`; `legacy-tracked/scripts/a11_q3_dflash_n4_results.json` |
| [A11 DFlash n4 — Qwen3.6 UD-Q4_K_XL](2026-09-14_a11-dflash-q4-stress.md) | Датированный отчёт; границы и проверка — в тексте | Источники и условия — в отчёте |
| [A11 DFlash n4 — Qwen3.6 UD-Q3_K_XL](2026-09-14_a11-dflash-q3-stress.md) | Датированный отчёт; границы и проверка — в тексте | Источники и условия — в отчёте |
| [C13 — Gemma-4-12B-v2 Q6_K + MTP-драфт: max контекст и оптимальные параметры (2026-09-08)](2026-09-08_c13-gemma4-v2-mtp.md) | Датированный отчёт; границы и проверка — в тексте | [c13_server_gemma.py](../../scripts/c13_server_gemma.py); [c13_sweep_nmax.py](../../scripts/c13_sweep_nmax.py) |
| [B18 — свежий ik_llama, defer-ple и CUDA graphs на Windows (2026-09-08)](2026-09-08_b18-ik-defer-ple.md) | Датированный отчёт; границы и проверка — в тексте | `legacy-tracked/scripts/b18_results.jsonl`; `legacy-tracked/scripts/b18_old_nodefer.log` |
| [A9 — A/B mainline llama.cpp: 50f068f vs 458681e (2026-09-08)](2026-09-08_a9-mainline-ab.md) | Датированный отчёт; границы и проверка — в тексте | [a9_ab_runtime.py](../../scripts/a9_ab_runtime.py); `legacy-tracked/scripts/a9_ab_runtime_results.jsonl` |
| [A11 — DFlash n4: большие тексты, реальные контексты, HumanEval и агентский стресс](2026-09-08_a11-dflash-stress.md) | Датированный отчёт; границы и проверка — в тексте | `legacy-tracked/scripts/a11_niah_real_server.log`; `legacy-tracked/scripts/a11_niah_real_results.json` |
| [A10 — DFlash против MTP на Qwen3.6-35B-A3B (2026-09-08)](2026-09-08_a10-dflash-vs-mtp.md) | Датированный отчёт; границы и проверка — в тексте | `legacy-tracked/scripts/a10_sweep_results.jsonl`; `legacy-tracked/scripts/a10_baseline_64k.log` |
| [E1: Новый билд llama.cpp HEAD (03:47 build-cu12-e1) — A/B и MTP retest](2026-09-01_e1-newbuild-mtp-retest.md) | Датированный отчёт; границы и проверка — в тексте | Источники и условия — в отчёте |
| [B11: MTP n-max @512k — гипотеза подтверждена (2026-08-29)](2026-08-29_b11-mtp512-nmax.md) | Датированный отчёт; границы и проверка — в тексте | [b11_mtp512_sweep.py](../../scripts/b11_mtp512_sweep.py); `legacy-tracked/scripts/b11_mtp512_results.jsonl` |
| [Отчёт: MTP mainline vs форк (2026-08-17)](2026-08-17_mtp-mainline-vs-fork.md) | Датированный отчёт; границы и проверка — в тексте | [gguf_inspect.py](../../scripts/gguf_inspect.py) |
| [Отчёт: A1/A2 завершено + A5 первая часть (2026-08-17)](2026-08-17_mtp-gpu-and-a5-part1.md) | Датированный отчёт; границы и проверка — в тексте | Источники и условия — в отчёте |

## Контекст, KV, fit и память

| Документ / эксперимент | Тип и границы | Доступные runner / raw evidence |
|---|---|---|
| [D6: --no-mmap (--load-mode none) — проверка бага «VRAM + RAM x2»](2026-08-31_d6-nommap-q2xl.md) | Датированный отчёт; границы и проверка — в тексте | [d6_nommap_ab.py](../../scripts/d6_nommap_ab.py); [d6_nommap_tg.py](../../scripts/d6_nommap_tg.py) |
| [B14: `--load-mode none` на 512k (2026-08-29)](2026-08-29_b14-loadmode-none-512k-q2xl.md) | Датированный отчёт; границы и проверка — в тексте | [b14_loadmode_none.py](../../scripts/b14_loadmode_none.py); `legacy-tracked/scripts/b14_llama_loadmode_none.log` |
| [B13: 512k БЕЗ mmproj — Q2_K_XL (2026-08-29)](2026-08-29_b13-512k-nommproj-q2xl.md) | Датированный отчёт; границы и проверка — в тексте | [b13_512k_nommproj.py](../../scripts/b13_512k_nommproj.py); `legacy-tracked/scripts/b13_llama_nommproj.log` |
| [B2: контроль `-b 4096 -ub 4096` в ncmoe-режиме (заявка PP 93->475 t/s)](2026-08-28_b2-batch-ab-ncmoe16.md) | Датированный отчёт; границы и проверка — в тексте | [b2_batch_ab.py](../../scripts/b2_batch_ab.py); `legacy-tracked/scripts/b2_batch_ab_results.jsonl` |
| [B12 — Согласование fit-ctx с -c для Q4_K_XL (2026-08-28)](2026-08-28_b12-fitctx-q4xl.md) | Датированный отчёт; границы и проверка — в тексте | Источники и условия — в отчёте |
| [B1 ncmoe-свип: UD-Q4_K_XL (22.85 ГБ) @ -c 32768, locked 2800, q8_0 KV, MTP n3, thinking off](2026-08-26_b1-ncmoe-sweep-q4xl.md) | Датированный отчёт; границы и проверка — в тексте | `legacy-tracked/scripts/b1_ncmoe_sweep_results.jsonl` |
| [B17: Разброс MTP acceptance / TG — Q2_K_XL @256k, locked 2800](2026-08-25_b17-tg-spread-q2xl.md) | Датированный отчёт; границы и проверка — в тексте | [b17_tg_spread.py](../../scripts/b17_tg_spread.py) |
| [B17: влияние temperature на TG (MTP acceptance) — Q2_K_XL @256k](2026-08-25_b17-temp-sweep-q2xl.md) | Датированный отчёт; границы и проверка — в тексте | [b17_temp_sweep.py](../../scripts/b17_temp_sweep.py) |
| [Отчёт: Q2_K_XL 512k/2 слота + LCP-кэш (2026-08-21)](2026-08-21_512k-lcp-q2xl.md) | Датированный отчёт; границы и проверка — в тексте | Источники и условия — в отчёте |
| [Отчёт: Q2_K_XL 256k/1 слот — лесенка q4_0 vs q8_0, ПЕРЕСНЯТО на зафиксированных частотах (2026-08-21)](2026-08-21_256k-ladder-q2xl.md) | Датированный отчёт; границы и проверка — в тексте | Источники и условия — в отчёте |
| [Отчёт: Q2_K_XL в fit + максимальный контекст и KV-кэши (2026-08-20)](2026-08-20_maxctx-and-kv.md) | Датированный отчёт; границы и проверка — в тексте | Источники и условия — в отчёте |
| [Отчёт: A3 — KV bf16 против q4_0/q8_0 (2026-08-20)](2026-08-20_a3-kv-bf16.md) | Датированный отчёт; границы и проверка — в тексте | Источники и условия — в отчёте |

## Другие модели и методики

| Документ / эксперимент | Тип и границы | Доступные runner / raw evidence |
|---|---|---|
| [C4 — Qwen3.6-28B-REAP20-A3B Q3_K_M: лестница контекста до 251 811 токенов (2026-09-30)](2026-09-30_c4-reap20-q3km.md) | Выполнен 30.09.2026, в `main` возвращён 26.12.2026 из невлитой ветки; retrieval 5/5, RU/agent smoke 4/5 (фактическая ошибка) | [c4_reap20_context_ladder.py](../../scripts/c4_reap20_context_ladder.py); [c4_ru_quality.py](../../scripts/c4_ru_quality.py); raw evidence: `D:\AI\evidence\benchmark-models\C4\20260930-reap20-q3km\` |
| [Bonsai 2 27B (PQ2_0) — Long-Context Real-World & LiveCodeBench Lite](2026-09-21_bonsai2-pq2-benchmarks.md) | Датированный отчёт; границы и проверка — в тексте | [bonsai_livecodebench_n1.py](../../scripts/bonsai_livecodebench_n1.py); [bonsai_pq2_realctx.py](../../scripts/bonsai_pq2_realctx.py) |
| [A10: DFlash2 против MTP на Qwen3.6-35B-A3B — воспроизведение](2026-09-08_a10-reproduction-guide.md) | Датированный отчёт; границы и проверка — в тексте | [a10_dflash_sweep.py](../../scripts/a10_dflash_sweep.py); [a10_dflash_262k_probe.py](../../scripts/a10_dflash_262k_probe.py) |
| [Агентский батарейный прогон: Q2 / Q3 / Q4 Stress Benchmark](2026-09-02_agent_suite_q4_baseline.md) | Датированный отчёт; границы и проверка — в тексте | Источники и условия — в отчёте |
| [D3: ollama-референс vs llama.cpp — тезис «медленнее в 3 раза» НЕ подтверждён](2026-08-31_d3-ollama-granite.md) | Датированный отчёт; границы и проверка — в тексте | [d3_ollama_test.py](../../scripts/d3_ollama_test.py); `legacy-tracked/scripts/d3_ollama_results.json` |
| [D4 — Vision-тест на аномалию зацикливания UD-квантов](2026-08-30_d4-vision-q2xl.md) | Датированный отчёт; границы и проверка — в тексте | [d4_vision_test.py](../../scripts/d4_vision_test.py) |
| [D2: Windows vs WSL2 (Linux) — скорость llama.cpp на RTX 4060 Ti](2026-08-29_d2-windows-vs-wsl2-q2xl.md) | Датированный отчёт; границы и проверка — в тексте | Источники и условия — в отчёте |
| [D1 book-test 2026-08-29 19:46:45 — Qwen3.6-35B-A3B-UD-Q2_K_XL (baseline, 256k, q8_0 KV, MTP n3, locked 2800) @ :8110](2026-08-29_d1-book-test-q2xl.md) | Датированный отчёт; границы и проверка — в тексте | Источники и условия — в отчёте |
| [A8: presence_penalty sweep — Q2_K_XL @256k baseline (locked 2800)](2026-08-29_a8-presence-penalty-q2xl.md) | Датированный отчёт; границы и проверка — в тексте | Источники и условия — в отчёте |
| [A8 доп: presence_penalty на длинной генерации — Q2_K_XL baseline](2026-08-29_a8-presence-penalty-longgen-q2xl.md) | Датированный отчёт; границы и проверка — в тексте | Источники и условия — в отчёте |
| [B16: лесенка глубин UD-Q3_K_XL full GPU @locked 2800 (rerun2/rerun3), 2026-08-26](2026-08-26_b16-ladder-q3xl-fullgpu.md) | Датированный отчёт; границы и проверка — в тексте | Источники и условия — в отчёте |
| [Отчёт: батарея скачанных моделей (2026-08-20)](2026-08-20_multi-model-battery.md) | Датированный отчёт; границы и проверка — в тексте | Источники и условия — в отчёте |
| [Отчёт: Book-тест A4/A5 — качество длинного контекста (2026-08-20)](2026-08-20_booktest-a4-a5.md) | Датированный отчёт; границы и проверка — в тексте | [book_test.py](../../scripts/book_test.py) |
| [Отчёт: Qwen3.6-35B-A3B-TQ3_4S (2026-08-17)](2026-08-17_qwen3.6-35b-a3b-tq3-4s.md) | Датированный отчёт; границы и проверка — в тексте | Источники и условия — в отчёте |
| [SWIFT15 — initial local evaluation (2026-10-26)](2026-10-26_SWIFT15-initial.md) | Запись о состоянии: pipeline остановлен на этапе загрузки; качество и MTP не установлены | Raw evidence — в отчёте |
| [LOOPEDQWEN4EXP — Looped-Qwen3.8-Flash-Next smoke (2026-12-09)](2026-12-09_LOOPEDQWEN4EXP-smoke.md) | Движок форка собран (0.1.70, --loop-adapter), адаптер 280 990 961 B SHA совпадает с карточкой; прямой smoke t1 (stock, без адаптера) и t2 (--loop-passes 2) PASS — 200 + 16 completion-токенов (reasoning_content, decode t2 28.4/32.2 tok/s, MTP 10/15); регистрация в llama-swap 38/2 id подтверждена и откачена после теста (живой шлюз 36/0); холодный POST t2 через шлюз 500 — открытый пункт (engine parity тем же cmd вне шлюза ОК); скорость/контекст/quality — не этот шаг | Evidence: `D:\AI\evidence\benchmark-models\LOOPEDQWEN4EXP\`, профили `profiles\looped-qwen4exp-t{1,2}-64k.json` |

## QA-сводки

| Документ / эксперимент | Тип и границы | Доступные runner / raw evidence |
|---|---|---|
| [QA battery 2026-08-29 04:13:09 — model on :8110](qa_battery_0413.md) | Историческая QA-сводка; дата/профиль — в тексте | Источники и условия — в отчёте |
| [QA battery 2026-08-25 03:06:06 — model on :8110](qa_battery_0306.md) | Историческая QA-сводка; дата/профиль — в тексте | Источники и условия — в отчёте |
| [QA battery 2026-08-25 01:04:00 — model on :8110](qa_battery_0104.md) | Историческая QA-сводка; дата/профиль — в тексте | Источники и условия — в отчёте |
| [qa_battery_0101](qa_battery_0101.md) | Историческая QA-сводка; дата/профиль — в тексте | Источники и условия — в отчёте |

При добавлении отчёта обновить этот индекс по [правилам документации](../document_writing.md). Исторические файлы не переименованы.

## PDF-экспорты и генератор

- [Mirai hybrid deployment guide (PDF)](mirai-s-hybrid-deployment-guide.pdf) — существующий экспорт; после исправления C24 не пересоздавался, сведения могут расходиться с Markdown.
- [Mirai quickstart guide (PDF)](mirai-s-quickstart-guide.pdf) — существующий экспорт; актуальность содержимого отдельно не проверялась.
- [Генератор hybrid PDF](generate_mirai_hybrid_guide_pdf.py) — исходный генератор; наличие файла не подтверждает соответствие исправленному профилю.
