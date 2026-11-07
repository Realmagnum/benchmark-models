# FLASHNEXT31 — Flash-Next UD-IQ4_XS v3.1 + Strata DFlash2

Дата: 2026-11-05. Статус: planned; inference и загрузка весов не выполнялись.

## Рабочий контракт

Выбрать лучший локальный профиль в порядке: максимальный устойчивый полезный контекст → скорость → качество. Качество и корректность API имеют обязательный минимальный порог. Подготовка не разрешает reload, переключение assistant или вытеснение рабочих клиентов. Не менять CUDA 12.x, драйвер и существующие runtime; Linux CUDA13 из рецепта не копировать на Windows. Один тяжёлый runtime за раз.

## Основание и ограничения

- [Рецепт автора](https://github.com/alesha-pro/qwen38-flashnext-strata-4x3090): Strata 0.2.10 / engine 0.1.56, UD-IQ4_XS Dynamic v3.1, DFlash2, int8 KV, окно 262144. Автор использует EPYC 7642, 256 GB RAM и RTX 3090; опубликованные decode-таблицы достигают 128K, не доказывая плато до 256K. Режим: greedy, no-thinking, 512 output, fresh prompts, warm expert cache. Новый код и копирование с переименованиями — разные workloads.
- [Релиз Strata](https://github.com/Niko1221/Strata/releases/tag/v0.2.10): поддержка/ускорение DFlash2 зависит от платформы и длины ответа. Локальная совместимость Windows CUDA12/sm_89 пока не проверена.
- Локально 2026-11-05: nvidia-smi сообщает RTX 4060 Ti, 16380 MiB, driver 610.88; D: свободно 6192115712 bytes. Это препятствие скачиванию полного комплекта; ничего автоматически не удалять.
- В рецепте около 65 GB весов плюс 29 GB n-gram shard. `--ple-io direct` позволяет читать таблицу с диска. Это не доказательство RAM-fit: нужны runtime-specific resident/working-set/commit измерения. Оценка по сумме RAM+VRAM или по полному размеру GGUF недостаточна.
- Заявление +15% Terminal Bench/DeepSWE из сообщения пользователя не подтверждено здесь первичным отчётом с методикой; не использовать как локальный результат.

## Что использовать из существующих работ

- [Workflow](../../docs/EXPERIMENT_WORKFLOW.md), каталог `catalog_models.yaml`, существующие wrappers/harness до создания нового runner.
- QNS S и S-small: канонические `D:/AI/models/strata-qns/S/pack` и `S-small/pack`; профиль/точный ID прочитать из действующего llama-swap перед запуском. [Референс](../../docs/RESULTS/2026-10-20_flash-next-qns-reference.md) исторический, не актуальный замер.
- [Sage C26 256K](../../docs/RESULTS/2026-10-28_c26-sage-256k-stability.md), [Mirai validation](../../docs/RESULTS/2026-10-13_mirai-s-audit-and-validation.md): использовать задания/проверки, но сравнивать свежими matched runs. Исторические скорости не включать в новую общую таблицу как одновременно измеренные.
- [DFLASH2](../../docs/DFLASH2.md): прежний C18 — другой target Qwen3.6-35B; его draft и оптимальные n не переносить. Деградация на длинном контексте — причина повторить long gate, не доказательство провала нового draft.

## Последовательность

1. **Preflight без нагрузки.** Проверить текущие profile/pins, /running, клиентов, RAM/commit, NVMe/диск и catalog. Зафиксировать recipe commit и tree, Windows/CUDA12 артефакт Strata 0.2.10, executable SHA и help. Проверить `ple-io direct`, DFlash2, int8 KV, vision, cvec и управление процессом именно на этом build. Если платформенный путь отсутствует — остановить запуск, оформить несовместимость; не менять CUDA автоматически.
2. **Disk/RAM gate.** Получить точные bytes четырёх shards, projector, draft, pack и временных outputs. Оценить peak disk с pack conversion и запасом; согласованное размещение только D:/AI. Проверить существующие идентичные файлы по SHA, не предполагать совпадение n-gram с прежними квантами. До появления места не скачивать. RAM budget считать с ОС, dense, experts, draft, KV, vision, buffers; paging и hard faults измерять. Не объявлять невозможность только по размеру файлов.
3. **Артефакты.** Закрепить revisions из manifest, проверить upstream SHA/LFS, собрать отдельные pack/draft, записать фактические hashes. Не перезаписывать старые. Нужен именно Flash-Next DFlash2. Сначала без session patch и control vector.
4. **Lifecycle/smoke в разрешённое окно.** Новый явный model ID, отдельный loopback upstream и штатный дочерний процесс gateway. Проверить load/unload, возврат VRAM, русский, арифметику, JSON с типами, tool call → tool result → final, SSE finish/[DONE]. DFlash2 подтвердить логом/acceptance; pattern `qwen3.8-flash-next-unsloth-*` и `drafting=dflash2` проверить против кода. Тихий fallback на MTP — не DFlash2 результат.
5. **Контекст — первый критерий.** Smoke 8K, затем реальные входы 64K, 128K, 150K, 180K, 200K, 250K. K здесь = 1000 токенов; allocated window 262144. Считать родным tokenizer с template/tools, оставлять минимум 8192 на reasoning/output; верхняя граничная точка только в остатке окна. Не расширять RoPE ради большей цифры. На каждой ступени: несколько ключей на 5/25/50/75/95%, связанные факты в разных частях, distractors, проверяемая правка кода по нескольким файлам. Никакого truncation. Верхние успешные точки повторить на трёх разных входах; затем час смешанных запросов, смена бесед и cache reuse. OOM/loop/error/incomplete SSE останавливает зависимую матрицу.
6. **Скорость на общем устойчивом окне.** Контроли: QNS S, S-small; затем актуальный лучший Sage/Mirai по наличию и бюджету. Это best-profile сравнение всего стека, не изолированное доказательство преимущества IQ4. Внутри нового target — matched no-spec → MTP → DFlash2, меняя только drafter. Начать DFlash2 draft-conf 0.5, сопоставить с default 0.35 после gates; 0.65 лишь при обосновании. RU vocabulary проверить отдельно. Reserve GPU подобрать для одной 16GB карты; числа multi-GPU из рецепта не переносить.
7. **Батарея.** Новый код, правка существующего кода, RU/EN prose: отдельно no-thinking 512 tokens для воспроизведения автора и реальная agent/reasoning нагрузка 2048–8192 output. Три measured повтора после отдельно записанного warmup; AB/BA. Измерять cold load, fresh PP, TTFT reasoning/text/tool, native decode, E2E, usage, acceptance, RAM/commit/VRAM, paging, failures. Cache reuse — отдельная серия. Для плато заранее: TG на 250K не ниже 90% TG на 16K на одинаковом задании, с показом разброса; PP/TTFT сообщать независимо.
8. **Качество и UNC.** До скорости обязательные smoke; после capacity — минимум 20 фиксированных coding/agent задач с исполняемыми проверками в изоляции, RU, JSON/tools, long semantic tasks. Зафиксировать corpus revision до runs. Порог: все критические JSON/tool/retrieval проверки пройдены; по остальной батарее отставание от baseline не более одной задачи из 20 (это screening, не статистическое доказательство равенства). Vector mix-r1 добавить отдельным A/B на том же target; не смешивать эффект кванта, runtime и аблитерации. Проверить benign false refusals, loops и выполнение инструкций. Vision проверить отдельно с projector и измерением его memory cost.
9. **Два агента.** Сначала проверить admission/queue. Два реально перекрывающихся запроса, если runtime поддерживает, отдельно от сериализации; 2×128K не считать 2×256K. Измерять fairness, TTFT, aggregate throughput, correctness и peak memory. При отсутствии concurrent decode явно отметить очередь. Single-session context остаётся первым критерием пользователя.
10. **Решение и откат.** Сохранить все failures и raw evidence. Восстановить исходные profile/pins, проверить SSE на исходном маршруте и отсутствие orphan. Победитель: сначала максимальная пройденная ступень с порогом качества, затем скорость на равном контексте с учётом TTFT/E2E, затем качество. Если новый профиль теряет 250K ради быстрого short decode — основной маршрут не заменяет. Session patch — отдельный поздний эксперимент.

## Результат следующего этапа

Preflight должен дать: точные artifact sizes/hashes и platform support, RAM/disk budget, совместимый запуск и список нерешённых blockers. Только после этого статус ready. План не означает установленную или протестированную модель. Raw evidence: `D:/AI/evidence/benchmark-models/FLASHNEXT31/<run-id>/`; runner выбирать после проверки API, не создавать фиктивную рабочую команду заранее.

## Обновление preflight 2026-11-06

D: свободно 144.16 GiB, прежний disk intake blocker снят. HF pinned revision: четыре GGUF суммарно 93672359738 bytes (87.24 GiB), projector 907542944 bytes. Для полного скачивания место есть; peak с отдельным pack, draft и временными файлами ещё проверить, поскольку второй комплект весов может превысить остаток. GitHub release API подтверждает отдельный Windows CUDA12 engine 0.1.56 (915332848 bytes) и control zip (73292001 bytes); runtime support sm_89/flags ещё не проверен запуском. Загрузка не начата, live gateway не изменён.

## Подготовка UD-IQ3_XXS 2026-11-06

Пользователь выбрал Unsloth UD-IQ3_XXS вместо UD-IQ4_XS. Скачаны четыре GGUF и projector, SHA-256 всех пяти пересчитаны и совпали с pinned revision. Нативный pack и tokenizer собраны, DFlash2 q4_0-selq4 совпал с SHA автора. Strata engine 0.1.56 Windows CUDA12 распакован после SHA-проверки. Engine help содержит direct PLE и DFlash2. Подготовлен context_gate.py с записью SSE и фактических prompt tokens. Рабочий шлюз держит IQ2_XS 128K, запуск теста не состоялся: политика отклонила команду подготовки сценария временной выгрузки и восстановления. Метрики 250K, скорости и качества отсутствуют.

IQ2_XS выгружен по указанию пользователя, 15414 MiB VRAM свободно до запуска. Изолированный Strata на 8095 загрузил UD-IQ3_XXS с DFlash2 без MTP, окно 262144. Первый smoke 7475 токенов прошёл retrieval/SSE, но не попал в допуск длины. Исправлен разделитель повторов в runner, повтор 7889 токенов прошёл. Начат 64K gate. Evidence: D:\AI\evidence\benchmark-models\FLASHNEXT31\ud-iq3-xxs-context.

### Проверка KV 2026-11-06

Все три свежих запроса по 249899 токенов прошли retrieval и SSE. Третий показал 330.2 PP и 8.6 TG против 1014.2–1118.7 PP и 14.4–27.3 TG на первых двух. Позже наблюдались одновременно два Strata процесса, поэтому изоляция третьего измерения требует сверки timestamps. Три запроса подтверждают retrieval, часовая нагрузка и сложные long-context задачи остаются отдельными воротами.

kv_sweep.py запускает по одному процессу. На 262144 меняет resident KV 32768 → 24576 → 20480. Затем при resident 32768 уменьшает окно до 196608, 131072 и 65536. Одинаковый свежий вход около 64K и лимит 512 выходных токенов. Сравнить фактический usage, кэш и слоты экспертов, RAM/file tiers, PP, TG, TTFT, draft acceptance и finish. ISTA IQ3_XXS 262144/32768 (Strata 0.1.50, MTP) исторически: свежий 109304 вход и 649 выход — 874.8 PP, 34.8 TG. Запрос на 90088 с reuse 90055 — 47.9 TG. Фактический максимум в этом логе 113441; 250K для ISTA этим логом не установлен.

### Изолированное A/B на 512 токенах

На двух свежих 66-token заданиях генерации кода при 262144/32768 Unsloth DFlash2 tail0 дал 29.6/32.2, tail7 — 42.2/45.2, ISTA MTP tail7 — 47.9/48.4 tok/s. Медианы 30.9 / 43.7 / 48.15. Tail7 изменяет вычисление и вывод, проверка качества обязательна. Не переносить выигрыш на 250K. KV sweep даёт небольшой выигрыш 256K/20K на 64K retrieval, длинный финал проверяет этот профиль против ISTA, QNS S-small и QNS S на свежих 64K/250K. Источник: D:/AI/evidence/benchmark-models/FLASHNEXT31/ud-iq3-xxs-context/.


### Исторический контроль QNS

На окне 262144 старый свежий 250000 вход: S-small 1007.5 PP и 24.0 TG на 22 токенах, S 1001.4 PP и 22.6 TG. Продолжение с ~250K KV reuse и 768 выходных: S-small 48.8/56.1/57.6 TG, S 47.5/51.4/48.6 TG. Источники: D:/!Projects/llama-swap/logs/qns-small-long-256k.log и qns-s-long-256k.log. Для вывода о скорости свежего длинного кода нужны результаты long_finals.py. Код при лимите 512 оценивать по длине и finish_reason, а correctness — отдельными завершёнными заданиями.


### Завершённая матрица скорости

Все четыре профиля вернули 5/5 значений на свежих 249899 токенах. Все четыре обработали свежие 249925 токенов и сгенерировали 512 токенов кода с полным SSE. Каждый ответ на код достиг лимита length. Это замер decode, а качество кода проверяется отдельно.

| Профиль | TG 63913 | PP 249925 | TG 249925 | TTFT 249925, с | E2E 249925, с |
|---|---:|---:|---:|---:|---:|
| QNS S-small, MTP, 256K | 52.5 | 1147.3 | 51.8 | 218.09 | 227.92 |
| ISTA IQ3_XXS, MTP, tail7, 256K/32K | 45.5 | 1177.5 | 47.4 | 212.48 | 223.27 |
| Unsloth UD-IQ3_XXS, DFlash2, tail7, 256K/20K | 41.8 | 1121.6 | 47.1 | 223.09 | 233.92 |
| QNS S, MTP, 256K | 43.5 | 1104.7 | 45.5 | 226.50 | 237.70 |

Один свежий кодовый замер на профиль и глубину. QNS S-small выбран для проверки качества как лидер TG, ISTA как лидер TTFT/E2E. Измеренная разница TTFT 5.61 с, расчётная компенсация за счёт TG наступает около 3130 выходных токенов при сохранении скоростей. Это экстраполяция, не измерение. Evidence: long-finals-20261106-231114, скрипт summarize_finals.py. Проверка качества запущена отдельно.

## Продолжение: оптимизация именно Unsloth UD-IQ3_XXS

Сравнение с ISTA/QNS фиксирует ориентиры, но не закрывает настройку Unsloth. Все варианты проходят screen при выделенном 262144 окне, на одинаковом свежем 64K коде и отдельном копировании для lookup. Результат по копированию не переносить на генерацию нового кода. Для каждого запуска сверять фактические engine argv, mode, acceptance и suffix counters. Native pack требует spec >=2; контроль без предложений отключает MTP и lookup, но оставляет валидное окно verifier.

1. Драфтер: DFlash2 ref и conf 0.35/0.5/0.65, spec 4/6/8. MTP n2/n3/n4/n6/n8, с lookup, без lookup, lookup chain. Отдельные контроли lookup-only и verify-only. При поддержке MTP Q4, vocab и порог — следующий однофакторный шаг.
2. RAM: native mmap, resident budget 24/28/32/36/40 GiB с замером фактического clamp, resident complement, arena (только если помещается), direct/mmap для PLE при одном и том же бюджете. PLE RAM около 27 GiB тестировать после memory feasibility; проверить комбинацию по headroom RAM/commit. PLE — таблица эмбеддингов, отдельна от suffix lookup.
3. Варианты оптимизации: tail7 с проверкой качества, adaptive overlap, expert cache per-layer, CPU pool workers и chunk auto:8192/16384/32768 при фиксированном победившем режиме. Выбирать по реальным стадиям bottleneck, по одному фактору. Системные настройки Windows и pagefile считать отдельными условиями.
4. Финал: лучший профиль Unsloth и опорный повторить на свежих 128K/250K, минимум два независимых длинных задания с корректностью, новый код и completion, контроль памяти и stability. Отдельно TTFT, prefill, decode, E2E, reuse и подтверждённый контекст. Сравнение с QNS и ISTA остаётся контрольной группой.

### Результат первого sweep драфтеров

14/14 конфигураций завершили свежие 63913-token code и 10150-token copy, по 512 выходных токенов. Скорость TG code: verify-only 27.9, lookup-only 28.2, MTP n2/n3/n4/n6/n8 36.1/35.5/41.8/38.7/37.9, MTP n4 без lookup 40.4, n4 lookup-chain 40.2, DFlash2 conf 0.35/0.50/0.65 41.1/41.7/44.5, DFlash2 spec 4/8 при conf 0.5 43.0/42.3. Copy: lookup-only 33.3, verify-only 27.3, DFlash2 ref 26.5; проверено 43 правильных строки в видимом префиксе, ответ обрезан лимитом. Native MTP реально загрузился с аргументом --mtp; lookup-only не загрузил MTP, а verify-only дополнительно выключил suffix и lookup-max-t. У всех профилей окно 262144 и resident KV 20480, бюджет 28 GiB, tail7. Это screening n=1. Сначала подтвердить conf 0.65 и spec4 отдельными повторами, затем проверить их комбинацию и лидера MTP на 250K. RAM sweep с фиксированным DFlash2 conf 0.5 начат. Raw evidence: unsloth-draft-*, unsloth-ram-*.

### Первый sweep памяти Unsloth

Свежий 63913-token code, 512 output, DFlash2 conf 0.5, 256K/20K. TG: native mmap 27.0, budget24 40.9, budget28 42.5, budget32 48.6, budget36 48.7, budget40 51.3, resident complement 50.4, arena auto 55.6. Arena 46.8 GiB, 41 GiB pinned slices, Windows commit left 1.1 GiB. Budget40 фактически 35.54 GiB и commit left 3.7 GiB. Resident complement фактически 36.07 GiB, 3.3 GiB file tier, commit left 3.7 GiB. Ни один из этих двух профилей не подтвердил полную резидентность complement. PLE mmap vs direct при 28 GiB: 42.8 vs 42.5 TG, 1171.9 vs 1173.8 PP. PLE ram реально заблокировала таблицу в RAM, но при парном 8 GiB бюджете экспертов дала 747.5 PP и 15.9 TG против direct 853.5 и 16.0. Это одно измерение на профиль. Не переносить arena или низкий commit на 250K без подтверждения. Серия CPU/cache/PP и комбинаций arena+DFlash2/MTP поставлена следом. Raw: unsloth-ram-20261107-033150, unsloth-tuning-*.

### Длинный финал Unsloth

Все четыре отобранных профиля прошли 5/5 retrieval и связанную цепочку K0→K2→K4→K1→K3 на свежем ~250K. Вывод кода ограничен 1536 токенами. DFlash2 budget32 adapt-async conf0.65: TG 55.8 на128K и51.6 на250K. Автоматический режим arena выбрал 32.22 GiB resident fallback: 48.9/47.2 TG. MTP n4 auto resident:42.4/41.2. MTP n4 budget32 minp0.35: следующий результат в raw. Полноценная arena не воспроизвелась при прежнем Windows commit. Дополнительная комбинация budget32+async+auto16K запущена последовательно. Все сравнения best-profile, не бит-точные A/B всех факторов одновременно.

Продолжение качества/устойчивости Unsloth: unsloth_validation.py ждёт завершённого combined и выбирает лучший E2E на одинаковых 249925+1536, запускает общую 13-case батарею, два HTTP-запроса с очередью и час свежих 250K/short циклов. Выбор E2E относится к этой фиксированной длине ответа. Ошибки качества сохраняются и требуют анализа до итоговой рекомендации.
