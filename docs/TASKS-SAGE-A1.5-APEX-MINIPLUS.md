# C26 — Sage-A1.5 APEX-I MiniPlus V2.1 на RTX 5070 Ti 16 GB

> **Статус:** planned; никаких измерений Sage на этой машине ещё нет.
> **Приоритет:** высокий, практический кандидат вместо/рядом с Mirai S.
> **Целевая система:** srv-test — Core i7-14700F, 128 GB RAM, RTX 5070 Ti 16 GB.
> **Изоляция:** не останавливать production/чужие процессы; тестовый сервер — только на свободном loopback-порту.

## 1. Идентификация артефакта

Под «Sage 1.5 Apex MiniPlus» понимается точный artifact:

- Model card: [IsValorum/Sage-A1.5-APEX-I-MiniPlus-V2.1-GGUF](https://huggingface.co/IsValorum/Sage-A1.5-APEX-I-MiniPlus-V2.1-GGUF)
- Base: [InternScience/Sage-A1.5](https://huggingface.co/InternScience/Sage-A1.5), Sage-A1.5 на базе Qwen3.6-35B-A3B.
- HF revision на дату подготовки плана: `d7a48aec858865a85b31f7d6848a134d1abdebec`; лицензия HF: Apache-2.0.
- GGUF: `Sage-A1.5.APEX-I-MiniPlus-V2.1.gguf`, 15,230,815,712 bytes (≈14.18 GiB / 15.23 GB); рядом `Sage-A1.5-mmproj.gguf`, 899,282,880 bytes. Перед скачиванием проверить локальный storage registry и продолжить неполный файл, не создавать дубликат.
- Кастомный APEX-I квант, не стандартный `Q4_K_M`: профиль смешанных tensor types, imatrix-калибровка 1,001,472 токенами. Model card описывает 40 гибридных слоёв, 256 routed micro-experts/layer, top-k=8, periodic full-attention anchors, встроенный MTP block. Это характеристики автора; качество квантования проверяется локально.
- 256K заявленный native context — не гарантия, что этот размер влезает/качественно работает при заданной конфигурации.

Не путать с **Sage-A1.5 Q4_K_M** (21.7 GB), обычным Sage-A1.5, или отдельными моделями `VAL-APEX MiniPlus`. Точная MiniPlus-квантовка здесь — Sage-A1.5.

## 2. Предварительная оценка скорости (не результат теста)

Референсы пользователя на RTX 4060 Ti 16 GB: Qwen3.6-35B-A3B Q2_K_XL + MTP n3 — до 115 tok/s короткий контекст и 74 tok/s @123k; Q3_K_XL — около 56 tok/s короткий контекст. Они получены на другой GPU и других квантах/режимах. RTX 5070 Ti (Blackwell, существенно выше пропускная способность памяти, чем Ada 4060 Ti) ускорит соответствующую нагрузку, но scaling не строго линейный: влияет runtime/kernel maturity, offload, cache, recurrent state, MTP acceptance, thermal/power limit.

Оценка для свободной генерации, после загрузки и при проверенной конфигурации:

- **Без speculation:** ориентир ~45–75 tok/s на коротком/среднем контексте.
- **Со встроенным MTP:** ориентир ~70–120 tok/s; верхняя часть диапазона — гипотеза, а не обещание. На 100k+ контексте ожидать более низкий throughput; отдельно проверить sustained decode.
- **Prompt Lookup / копирование из контекста:** не смешивать с обычной генерацией — может дать существенно больше и не отражает скорость нового текста.

Диапазон намеренно широкий и предварительный: это не прямой перенос замеров RTX 4060 Ti и не измерение RTX 5070 Ti. MiniPlus весит около 15.2 GB на диске, близко к 16 GB VRAM после учета CUDA context, compute buffers, KV/recurrent state и mmproj. Полный GPU offload может не пройти при большом `-c`; начать с text-only без mmproj, `--fit` без `-ngl`, затем проверить запуск с mmproj. 14700F и 128 GB RAM снимают риск RAM-capacity для частичного offload, но не устраняют пропускную способность CPU/RAM/PCIe bottleneck. Устойчивость fit и фактическое размещение важнее номинального размера файла.

### Спекулятивные альтернативы: DFlash2 и DSpark

**DFlash2 — исследуемый кандидат, но не считать его совместимым/быстрым заранее.** В локальном C18 (`docs/RESULTS/2026-09-30_c18-dflash2-vs-dflash.md`) на RTX 4060 Ti, target Qwen3.6-35B-A3B UD-Q3_K_XL, DFlash2 n3 дал 70.51 tok/s против 65.36 у DFlash n4 при выделенном 64k (+7.9%; acceptance 0.7233 против 0.5908). При allocation 131k результат развернулся: 41.16 против 63.90 tok/s (-35.6%), с высокой вариативностью. Это был контекстный allocation, а не фактически заполненный до 131k prompt; результат не доказывает провал на Sage, но запрещает экстраполировать короткий выигрыш.

Для Sage необходим отдельный DFlash2 drafter, совместимость которого с Sage-A1.5 и APEX-I MiniPlus не проверена. Публичный drafter, обученный на базовом Qwen3.6, может оказаться несовместимым по метаданным/токенизатору либо иметь низкий acceptance на fine-tuned Sage. Он также занимает дополнительную память (в C18 Q8_0 draft был около 560 MB); на карте 16 GB это может изменить fit/offload. В будущем тестировать только после loader/tokenizer smoke, подтверждения фактического DFlash2 backend и acceptance logs; сравнить baseline, встроенный MTP, DFlash n4 и DFlash2 с одинаковым workload. Отдельно мерить короткую генерацию и фактически заполненный длинный контекст.

**DSpark — не переключатель над MTP/DFlash и не готовый режим для этой модели.** Он расширяет DFlash двумя головами: Markov head для зависимости между позициями draft-блока и confidence head для оценки/планирования проверки кандидатов. Документация vLLM Speculators указывает `method: dspark`; в списке pretrained speculators доступен preview для GLM-5.2, а не Sage-A1.5. Нужны соответствующая реализация runtime и обученный под target speculator. До появления совместимых весов и подтверждённого backend DSpark для Sage считать недоступным; не обещать скорость и не закладывать в основной план как runnable конфигурацию.

**Приоритет тестов:** (1) baseline Sage, (2) встроенный MTP, (3) DFlash/DFlash2 только после проверки совместимости и fit, (4) DSpark только если появятся подходящие обученные веса/runtime. Prompt Lookup — отдельный профиль для copy-friendly задач, не смешивать его скорость со свободной генерацией.

> Ранее озвученный прогноз 140–155 tok/s на RTX 5070 Ti и утверждение, что MTP/Prompt Lookup уже «готовы из коробки» для этого GGUF, не подтверждены замерами или проверкой актуального runtime. Считать их гипотезой, не базовым прогнозом; сначала проверить поддержку artifact и измерить acceptance/fit.

## 3. Цель

Получить воспроизводимый профиль скорости, контекста и качества APEX-I MiniPlus на RTX 5070 Ti, сопоставить с доступными пользовательскими ориентирами на 4060 Ti без некорректного заявления о прямом A/B, и понять, годится ли он как основной локальный agent model.

Сначала проверить свежий llama.cpp mainline (`qwen35moe`/`qwen3_5_moe` и MTP на данном artifact); не предполагать, что заявленные в карточке `--draft-max 2`/флаги поддерживаются любым бинарником. Изучить `llama-server --help`, startup log и фактические counters. При неподдержке — зафиксировать blocker и подобрать совместимый upstream runtime; не выдавать обычный decode за MTP.

## 4. Этапы и протокол

### Фаза 0 — безопасная инвентаризация

- Проверить, что srv-test действительно имеет заявленные CPU/RAM/GPU, актуальные ОС, драйвер, CUDA, VRAM и свободное место; сохранить GPU clocks/power/temp.
- Проверить текущие процессы и VRAM; не убивать неизвестные процессы. При занятой GPU performance-профиль отложить.
- Проверить `catalog_models.yaml`/storage registry и локальные файлы по пути/размеру/SHA; проверить HF revision и exact file list. Скачать основной GGUF и mmproj только если отсутствуют/неполны; записать SHA256.
- Зафиксировать полный commit/build flags бинарника, `--version`, `--help`, GPU backend/kernel selection, ОС/драйвер/CUDA и sampler/template.

### Фаза 1 — загрузка и fit

1. Сначала текстовый профиль, один слот, без mmproj; проверить короткий smoke, exact GPU/CPU layer placement, загрузку и память.
2. Режимы: (A) fit full-GPU best-effort; (B) `--fit on` без `-ngl` для автоматического split. Не вручную форсировать `-ngl 99` для большого MoE-кванта.
3. Проверить `-c 8192`, `32768`, `65536`, `131072`; к следующему размеру переходить только после успешных prefill+generation с запасом VRAM ≥0.5 GiB и без системного paging.
4. Добавить mmproj отдельно и повторить smoke; измерить стоимость по VRAM и возможность vision input. Не держать mmproj загруженным, если тест text-only.
5. Для любого MTP-флага подтвердить, что runtime распознал MTP tensors и действительно включил speculation; сохранить предложенные/принятые draft tokens/acceptance. Если нет — режим отметить unsupported, а не считать baseline результатом MTP.

### Фаза 2 — performance matrix

Сравнить парно baseline и MTP; все режимы — один тестовый сервер за раз, `-np 1`, перезапуск процесса между конфигурациями, warm-up, очищенный KV cache. Начальный общий профиль: KV `q4_0`, context allocation 32768, Flash Attention on если поддержан, threads подобрать/зафиксировать; документировать любые обязательные отличия.

- Smoke: llama-bench `pp512`/`tg128` и проверка API generation.
- Основной TG: 128, 512 и 1024 output tokens на 0.5K, 4K, 16K и 32K actual prompt. Не измерять только короткую команду с повторением входа.
- Длинный контекст: actual prompt 32K, 64K, 96K, 128K; затем 150K/192K/256K только если metadata, runtime и fit допускают. На каждой ступени разделить prefill tok/s, TTFT, sustained decode tok/s и latency целевого ответа.
- Три повтора на профиль; чередовать порядок baseline/MTP. Записать median, min/max, output tokens/sec, characters/sec, prompt tokens, peak VRAM/RAM, GPU clock/power/temp, context allocation, cache state, MTP acceptance, errors.
- Использовать свободную генерацию нового текста отдельно от prompt-copy/refactor workloads. Lookup-тест можно добавить дополнительным профилем, явно пометив его как copy-friendly.

Сравнение с 4060 Ti — лишь ориентировочное: различаются GPU, модельный квант и параметры. Если актуальный доступ к обеим системам есть, позднее сделать matched-runtime A/B той же моделью, seed/prompts, фактическим prompt depth, sampler и output caps.

### Фаза 3 — качество и полезность агента

Применить пользовательскую benchmark battery: RU/EN QA и reasoning, coding (включая LiveCodeBench Lite на заранее закреплённых IDs), JSON/schema, tool-calling (single/multi-step), NIAH и book retrieval. Для длинного контекста использовать одинаковые корпуса и отдельно контролировать одинаковую глубину фактических токенов. Проверить context truncation, citations/quotes, русский язык, повторения, EOS и корректность инструментального JSON.

- Не объявлять score без фиксированного subset, evaluator и raw outputs.
- Baseline/MTP correctness сравнить на одинаковых prompt/seed/sampling; output parity и качество отдельно от ускорения.
- При наличии vision пройти отдельный тест с валидным изображением; не включать vision расходы в text-only throughput.
- AppWorld/большие suites — вторичная фаза после smoke и подтвержденной работы tools; фиксировать task IDs, clean state, timeouts и retries.

### Фаза 4 — вердикт

Рекомендовать практический профиль по сценариям: короткий чат, coding/tools, длинный контекст, vision. Сравнивать с уже замеренными моделями пользователя по matched task outcomes и wall-clock-to-success, не только tok/s. Записать все неудачные режимы, fit/OOM, context cap, несовместимые флаги и limitations.

## 5. Критерии завершения будущего прогона

- [ ] Model revision, files, hashes, runtime build и hardware state зафиксированы.
- [ ] Smoke успешен; full-GPU/fit и ресурсные ограничения документированы.
- [ ] Baseline и MTP либо оба измерены, либо честно указано, почему MTP недоступен.
- [ ] Скорость замерена повторно на коротком и нескольких контекстах, включая свободную sustained generation.
- [ ] Качество оценено на фиксированном наборе пользователя с raw evidence.
- [ ] Отчёт и findings добавлены в `docs/RESULTS/`, индекс и backlog обновлены.

Публикация этого плана не означает загрузку модели, запуск тестов или изменение production.

## Источники

- [Sage-A1.5 APEX-I MiniPlus V2.1 GGUF](https://huggingface.co/IsValorum/Sage-A1.5-APEX-I-MiniPlus-V2.1-GGUF) — карточка artifact, tensor map, MTP claim, commands, SHA revision.
- [Sage-A1.5 base model](https://huggingface.co/InternScience/Sage-A1.5) — 35B MoE, base architecture, capabilities, upstream benchmark claims.
- [Sage-A1.5 technical report](https://arxiv.org/abs/2610.28578) — проверять актуальность и содержание перед benchmark comparison.
- [Локальный каталог моделей](../catalog_models.yaml), [методика](METHODOLOGY.md), [стенд](RIG.md), [user benchmark battery](TASKS.md).
