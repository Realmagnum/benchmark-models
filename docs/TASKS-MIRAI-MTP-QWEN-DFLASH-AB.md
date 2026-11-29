# Комплексная задача: Mirai S + MTP vs Qwen3.6 Q2_K_XL + DFlash n4

> Статус: **planned**, измерения по этому протоколу не выполнены
> Дата плана: **2026-10-05**
> Приоритет: **высокий**
> Контур: `srv-test`, RTX 4060 Ti 16 GB
> Основа: [TASKS-MIRAI-BONSAI-AB.md](TASKS-MIRAI-BONSAI-AB.md)
> Production `:8089` и активные пользовательские серверы не трогать.

## Цель и границы сравнения

Получить воспроизводимое сравнение двух практических стеков на одной GPU:

- **A:** `Qwen3.8-27B-S-mirai.gguf` (Mirai S) + native **MTP n3**;
- **B:** `Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf` + **DFlash n4**.

Под «MTP Mirai S» здесь понимается Mirai S Qwen3.8-27B из исходного плана с включённым MTP. Qwen3.6 Q2_K_XL — target только стороны B. Это сравнение разных моделей, архитектур, сжатия и runtime; оно не позволяет объявить MTP или DFlash универсально лучшим алгоритмом.

Практический вопрос: какой стек лучше для Hermes/OpenCode по достижимому стабильному контексту, скорости на длинном контексте, качеству coding/tool use и времени до успешно выполненной задачи.

Порядок оценки: **максимальный стабильный полезный контекст → скорость на общем длинном контексте → качество и агентский результат**. Короткий TG считать дополнительной характеристикой. NIAH проверяет извлечение фактов, но не доказывает общее качество reasoning или достоверность ответов.

В эту задачу входят подготовка и выполнение benchmark-протокола после отдельного запуска работ. Создание данного плана не означает запуска тестов, загрузки моделей, сборки runtime или смены production-конфигурации.

## Матрица режимов

| ID | Target | Speculation | Назначение |
|---|---|---|---|
| A0 | Mirai S Qwen3.8-27B | off | Контроль для A1 |
| A1 | тот же файл Mirai S | MTP n3 | Основной участник A/B |
| B0 | Qwen3.6-35B-A3B UD-Q2_K_XL | off | Контроль для B1 |
| B1 | тот же файл Qwen3.6 Q2_K_XL | DFlash n4 | Основной участник A/B |

- Полные quality suites выполнять на **A1/B1**: ускорение включено с обеих сторон.
- A0/A1 и B0/B1 сравнивать на одинаковом фиксированном наборе sanity, coding, JSON, tools и performance prompts. Контрольные прогоны обязательны; полные пять suites для A0/B0 нужны только при выявленной регрессии или отдельном расширении задачи.
- Считать `speedup_A = TG(A1)/TG(A0)` и `speedup_B = TG(B1)/TG(B0)` на совпадающей нагрузке, KV и размещении памяти. Не использовать A1/B1 для измерения чистого эффекта speculation.
- MTP n3 и DFlash n4 фиксировать до основного тестирования. Sweep Mirai n1/n2/n4 — отдельный tuning-профиль с отдельными calibration tasks; победителя не выбирать по evaluation tasks.

## Модели и runtime

### A — Mirai S + MTP n3

- HF: `alesha-pro/Qwen3.8-27B-S-mirai-GGUF`.
- Файл: `Qwen3.8-27B-S-mirai.gguf`; MTP block уже входит в artifact.
- Runtime: pinned commit `alesha-pro/llama.cpp-mirai-s`, CUDA build для фактической GPU.
- Mirai compressed format требует специализированного fork. Не переквантизировать файл в обычный Q2 ради сравнения.
- По model card embedding остаётся в RAM; записывать фактическое GPU/CPU размещение, RAM и PCIe нагрузку. Не обозначать такой профиль как full-GPU.
- Стартовая конфигурация MTP из model card:

```text
-m <Mirai-S.gguf>
--spec-type draft-mtp
--spec-draft-n-max 3
```

Не подставлять Qwen3.6 MTP/draft в Mirai. Фактическую загрузку native MTP и число предложенных/принятых токенов подтвердить server log. При отсутствии поддержки в выбранном build A1 объявить blocked; A0 не выдавать за результат A1.

### B — Qwen3.6 Q2_K_XL + DFlash n4

- Target: `Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf`, конкретный локальный файл и source revision уточнить в Фазе 0.
- Известный по A10/A11 draft: `Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf`.
- Runtime: pinned build с `draft-dflash`; исторический `458681e` — reference для воспроизведения, не автоматически текущий build.
- Обязательная проверка GGUF metadata draft, target compatibility, tokenizer и `target_layers`. Не исправлять несовместимый artifact вручную.
- Профиль из локальной reproduction guide, после сверки с `--help` выбранного runtime:

```text
-m <Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf>
--model-draft <Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf>
--spec-type draft-dflash
--spec-draft-n-min 1
--spec-draft-n-max 4
--spec-draft-ngl all
```

Это именно DFlash n4, не DFlash2. Speculation и draft residency подтвердить логом; fallback без draft не засчитывать как B1.

## Правила воспроизводимости

1. Одна GPU, одна модель за раз, `-np 1`; никаких одновременных performance runs.
2. Свободный изолированный endpoint, предпочтительно `127.0.0.1:18110`. Проверить владельца порта и GPU-процессов; чужие процессы не останавливать. Если GPU занята, отложить измерения.
3. Одна ОС, driver, CUDA toolchain и политика clocks для A/B; фиксировать фактические частоты, power limit, температуру и throttling. 2800 MHz — историческая настройка стенда, применима только после проверки поддержки.
4. Для основного A/B одинаковые KV, context allocation, threads, batch/ubatch, Flash Attention и cache policy, если они поддерживаются обоими runtime. Старт: `q4_0/q4_0`, `-c 32768`, `-b 1024`, `-ub 512`, `-np 1`, `-fa on`.
5. Отдельный practical best-fit профиль допускает различный KV/offload/batch. Его не объединять с таблицей общего профиля. `q8_0/q8_0` проверить парно на 64k/128k, если оба стека помещаются.
6. Одинаковые содержательные system/user messages, tools, answer budget, sampling и evaluator. Использовать native корректный chat template каждой модели, а не навязывать шаблон другой архитектуры; сохранить template hash и rendered prompt.
7. Одинаковый seed не гарантирует одинаковые outputs между моделями/runtime. Неподдерживаемые параметры отмечать явно; не допускать молчаливого игнорирования.
8. Thinking on/off разделить. Для общего thinking-on профиля подтвердить одинаково измеряемый reasoning budget; если это невозможно, указать ограничение и сравнивать при общем total output cap. Thinking trace хранить отдельно от final answer и tool calls.
9. До запуска зафиксировать manifests, subsets, попытки, timeout, cache policy и scoring. Errors, refusals, malformed outputs, truncation, OOM и retries сохранять.
10. Между families перезапускать только тестовый server. Контрольный warm-up и очистка его cache обязательны; cold и cached latency считать раздельно.

## Единый harness и manifest

Переиспользовать структуру из Mirai/Bonsai-плана. На момент подготовки этого документа `experiments/cross_model_ab/` отсутствует; его создание является будущей работой.

```text
experiments/cross_model_ab/
  README.md
  configs/mirai_mtp_vs_qwen_q2_dflash.yaml
  client.py
  manifest.py
  run_suite.py
  normalize.py
  score.py
  report.py
  adapters/openai_chat.py
  adapters/appworld.py
  schemas/run-manifest.schema.json
  schemas/result.schema.json
```

Manifest: `run_id`, UTC timestamp, A0/A1/B0/B1, model/draft repo/file/revision/SHA256, runtime repo/commit/binary SHA256/build flags, OS/driver/CUDA, GPU/clocks/power, RAM/VRAM, tensor placement, context/slot/KV/batch/threads, speculation flags, rendered template hash, prompts/tools/reasoning/sampling/seed, dataset/scorer revisions, exact case IDs, timeout/retry/cache policy.

Runner проверяет `/health`, `/v1/models`, smoke и соответствие фактического режима manifest; сохраняет request/response/error и server timing, поддерживает resume по `(case_id, attempt, profile, config_id)`. Потеря cases, schema mismatch, скрытый fallback или несовпадающий subset должны завершать run с ошибкой. Scores пересчитываются отдельным pinned evaluator из raw outputs.

## Фаза 0 — инвентаризация и фиксация конфигураций

- [ ] Проверить branch/HEAD, dirty state и активные серверы; сохранить чужие незавершённые артефакты.
- [ ] Проверить hardware, свободную RAM/VRAM, GPU ownership, драйвер/CUDA/clocks.
- [ ] Проверить model/draft files, metadata и SHA256. Для незавершённой загрузки продолжать существующий `.part`, проверить размер/hash до переименования.
- [ ] Зафиксировать оба runtime commits и `--version/--help`, compiler/build flags; проверить CUDA architecture для RTX 4060 Ti.
- [ ] Собрать immutable manifests четырёх режимов и одинаковых datasets/scorers.
- [ ] Запустить только test endpoint; подтвердить A1 native MTP и B1 DFlash n4 по логу.

Acceptance: все четыре режима доступны, явно известны память/offload и механизм speculation. Непоместившийся ускоренный режим — результат fit-проверки, а не основание скрытно заменить его baseline.

## Фаза 1 — sanity и проверка speculation

Один фиксированный набор для A0/A1/B0/B1:

- 10 general/RU prompts и 10 coding prompts;
- 5 strict JSON и 5 structured tool-call prompts;
- thinking on/off, stop/EOS, repetition, OpenAI response shape;
- 2 follow-up с cache и cold counterparts;
- реальные prompts 16k/32k.

Greedy baseline/spec comparisons внутри одной модели выполнять с одинаковыми входами и cache policy. Сохранять token/output divergence и место первого расхождения; различие не объявлять автоматически quality regression или доказательством lossless. Проверить evaluator outcomes, sampling implementation и численные различия. При устойчивом падении correctness после включения speculation разобраться до полных suites.

Acceptance: нет gibberish/crash, parsing корректен, failures классифицированы, acceleration действительно активно. Отсутствие native tool call нельзя маскировать успешным текстовым описанием вызова.

## Фаза 2 — performance и реальный длинный контекст

### Короткий и средний контекст

Для A0/A1/B0/B1: `pp512`, `tg128` как smoke; основная генерация — фиксированный набор code, prose и structured/tool workloads с output cap 512–1024. Отдельно `4k`, `16k`, `32k`, `64k` фактической глубины prompt.

После warm-up минимум 3 измерения на case/config; блоки A/B менять местами между повторениями. Считать median и разброс, TTFT, prefill tok/s, decode tok/s, wall time, generated tokens, idle/peak VRAM/RAM, proposed/accepted draft tokens и acceptance denominator. Отдельно сравнить byte/character throughput: tokenizer разных моделей может делать tok/s несопоставимым по объёму текста.

### Лестница длинного контекста

Для A1/B1 пройти цели **64k → 128k → 150k → 180k → 200k → 250k actual prompt tokens**. Выделение `-c` выбирать с запасом на template и output, в пределах metadata/model/runtime limits. Указывать точное числовое значение каждой цели. 128k в таблице — цель 128 000 входных токенов, а `131072` — отдельное значение server allocation.

1. Проверить metadata обученного context и runtime cap; за предел не выходить без отдельно описанного extrapolation-профиля.
2. Использовать валидный UTF-8 корпус с source/hash/license; HTML error page не считать корпусом.
3. На каждой глубине: 3 независимых размещения needles (начало/середина/конец), multi-fact retrieval, минимум один RU вопрос с проверяемым ответом и одна задача на связи между удалёнными фрагментами.
4. Отдельно измерить sustained decode на code/prose continuation. TG по короткому needle-ответу не выдавать за устойчивую скорость длинной генерации.
5. Сохранять `usage.prompt_tokens`, server prompt timing, context allocation, cached tokens, output tokens, finish reason, latency, VRAM/RAM, acceptance и все ответы.
6. Проверить отсутствие silent truncation/context shifting. Prompt + output + служебные токены должны помещаться в слот.
7. Последнюю успешную точку повторить после restart; OOM/crash/timeout/quality failure записать отдельно. Выше runtime/model cap — `unsupported`, при fit failure — `OOM`, при неверном ответе — `quality-fail`.

**Две разные проверки:** одинаковый исходный документ с обоими token counts — сопоставимость содержания; отдельно калиброванный корпус с одинаковым actual token depth — стоимость глубины контекста. Эти серии не смешивать.

Если Mirai MTP останавливается на 128k, а B1 идёт дальше, общий парный A/B заканчивается на максимуме, который прошли оба. Более длинные точки B1 остаются отдельным capacity result. Не предполагать заранее, что Mirai MTP дойдёт до 250k.

Acceptance: общий stable context, индивидуальные пределы и причины ограничений; paired timing на общем длинном контексте, подтверждённом обработанными токенами. Для A0/B0 достаточно 64k и максимальной общей успешной точки для оценки вклада speculation.

## Фаза 3 — пять quality suites на A1/B1

Два раздельных профиля: `matched-budget` (одинаковые task/token/tool limits, pass@1) и `practical-agentic` (одинаковый wall-clock budget, до 3 попыток). Основную таблицу matched-budget выполнять с ускорением A1/B1; скорость не использовать как замену correctness. Общий context выбрать по fit-проверке до suite, без truncation задач.

| Suite | Объём | Протокол и метрики |
|---|---|---|
| LiveCodeBench Lite | 50 exact IDs | Одна revision/subset, prompt wrapper, язык и sandbox; pass@1, compile/runtime error, timeout, invalid extraction; task-level diff |
| BFCL v3 subset | 100–200 exact IDs | Single/multiple/parallel calls, nested arguments, irrelevant tools, multi-turn; официальный применимый scorer, valid call, function/arguments correctness, malformed/unknown call |
| MATH-500 | Все 500 | Общий answer extractor и reasoning policy; accuracy, категории, invalid extraction, timeout; никаких ручных исправлений ответов |
| IFEval | Полный pinned split | Official scorer; strict/loose prompt- и instruction-level metrics; leakage thinking в final отдельно |
| AppWorld | 50 exact IDs | Один scaffold, tools, task snapshots, max rounds и state evaluator; pass@1/pass@3 и wall time до успеха |

Все manifests фиксировать до run. Не называть произвольные 50 coding задач «LiveCodeBench Lite» без списка IDs и определения subset. Для stochastic-серии seeds и число attempts задавать заранее; один greedy прогон не выдавать за оценку stochastic variability.

## Фаза 4 — AppWorld pilot и агентский цикл

- Pinned `appworld` и agent scaffold revisions; 50 tasks stratified по difficulty/apps/task type.
- Pilot 5 задач на каждой стороне, затем 45 остальных. Pilot включать в итоговые 50 только при неизменном протоколе; при правках повторить обе стороны.
- Ground truth агенту не показывать. Каждая попытка стартует из чистого одинакового task snapshot; состояние между моделями/попытками не переносить.
- Matched-budget: 1 попытка, одинаковые rounds/tool calls/total token caps; per-task timeout — предохранитель, попадание в него учитывать явно.
- Practical-agentic: 3 независимые попытки с заранее заданными seeds и одинаковым budget каждой попытки; восстановление состояния и retries одинаковы.
- Infrastructure retry отличать от новой попытки модели. Сохранять первоначальную ошибку, причину и число повторов.

Метрики: first-attempt success, success хотя бы одной из 3 попыток (явно обозначить наблюдаемый `pass@3`), mean attempt success, all-3 success, state-check/partial score, turns/tool calls, generated/reasoning tokens, TTFT, full wall time, timeout/crash, malformed calls, retries и failure category.

Paired outcomes: `A1 win/B1 loss`, `B1 win/A1 loss`, `both win`, `both loss`; отдельно time-to-success и доля успешных задач в общем wall budget. BFCL smoke не заменяет AppWorld state evaluation.

## Анализ и правило выбора

- Per-suite scores и 95% confidence intervals; paired bootstrap по task IDs, для AppWorld три попытки одной задачи не считать независимыми задачами.
- Performance ratios считать на совпадающих cases/depths, показывать variability и число повторов. Code/prose/tool TG отдельно.
- Разницу в единичных задачах или малом subset не объявлять общим преимуществом; показать discordant cases и причины.
- Контекст считать полезным после проверки ответов и повторного run, а не только после успешной allocation.
- Рекомендацию дать по сценариям: общий длинный контекст, контекст сверх общего предела, coding, tools и bounded-time agent loop. При конфликте результатов указать tradeoff, не сводить всё к одному произвольному среднему баллу.
- Регрессию A1 относительно A0 или B1 относительно B0 расследовать отдельно; отрицательный результат не удалять.

## Время и ресурс

Сначала pilot и измерение скорости. До них длительность считать **неизвестной**: оценки Mirai/Bonsai не переносить автоматически на ускоренные A1/B1.

```text
suite_budget = сумма(prefill + decode + tools/evaluator + restart/warm-up)
AppWorld_budget = tasks × attempts × per_attempt_wall_cap × 2 участников
```

В итоговую оценку добавить контрольные A0/B0, performance repeats, long-context prefill и резервы retries. Зафиксировать per-suite/per-attempt caps до запуска; по исчерпании budget остановить suite с partial/timeout status и полной ведомостью пропущенных cases. Не отбрасывать неудобные или медленные задачи для улучшения среднего результата.

## Артефакты и отчёт

```text
experiments/cross_model_ab/results/<run_id>/
  config.json
  manifest/
  raw/<A0|A1|B0|B1>/<suite>/
  logs/
  scores/
  context_matrix.json
  performance.json
  comparison.json
  comparison.md

docs/RESULTS/YYYY-MM-DD_mirai-mtp-vs-qwen-q2-dflash-ab.md
```

Отчёт содержит model/draft hashes, commits/builds, hardware, command lines, templates/sampling/reasoning, datasets/IDs/scorers, общий и индивидуальный context limits, размещение памяти, quality scores/uncertainty, per-task outcomes, latency/TG/prefill/VRAM/RAM, speculation counters, failures/exclusions и ограниченность cross-model вывода.

Raw datasets/outputs хранить локально с учётом лицензии; в git — разрешённые manifests, hashes, scores и metadata. Не добавлять model weights, секреты или большие logs. Изменения текущего плана ограничены этим новым документом; существующие `TASKS.md` и Mirai/Bonsai-план сохраняются.

## Критерии завершения будущего benchmark run

- [ ] A0/A1/B0/B1 прошли smoke; A1/B1 speculation подтверждено.
- [ ] Выполнены парные performance runs и проверки вклада speculation.
- [ ] Лестница context пройдена до проверенного предела каждой стороны; общий максимум повторён.
- [ ] Все пять quality suites выполнены на одинаковых manifests для A1/B1.
- [ ] AppWorld содержит одинаковые 50 IDs, matched-budget pass@1 и practical 3 attempts.
- [ ] Scores воспроизводимо пересчитаны, failures и отсутствующие cases перечислены.
- [ ] Raw evidence сохранено, отчёт содержит uncertainty и сценарную рекомендацию.

Если часть suites или конфигураций недоступна, выпускать **partial/blocked report**, не объявлять полный A/B завершённым. Для сохранения одного плана эти критерии не требуют запускать benchmarks.

## Предлагаемые этапы фиксации результатов

1. План и config/schema harness.
2. Immutable model/runtime/dataset manifests и smoke.
3. Performance/context matrix и baseline controls.
4. LiveCodeBench/BFCL/MATH-500/IFEval.
5. AppWorld pilot и полный парный run.
6. Итоговый comparison и findings.

Commit/push и изменение production выполнять отдельным рабочим шагом в согласованной ветке; этот документ не предписывает push в `origin/main`.

## Источники и границы прежних результатов

- [Исходный план Mirai/Bonsai](TASKS-MIRAI-BONSAI-AB.md) — структура пяти suites и AppWorld протокол.
- [Mirai S model card](https://huggingface.co/alesha-pro/Qwen3.8-27B-S-mirai-GGUF) — проверена 2026-10-05: artifact включает MTP, опубликован профиль MTP n3. Fit и скорость на нашей RTX 4060 Ti ещё предстоит измерить.
- [Mirai runtime](https://github.com/alesha-pro/llama.cpp-mirai-s) — специализированный fork; exact commit фиксируется перед run.
- [A10 reproduction guide](RESULTS/2026-09-08_a10-reproduction-guide.md) — Q2_K_XL target, DFlash Q8 draft и исторические CLI/build.
- [A11 Q2 DFlash stress](RESULTS/2026-09-08_a11-dflash-stress.md) — прежний real-token long-context run; не новый результат этого A/B.
- [C18 DFlash2/DFlash](RESULTS/2026-09-30_c18-dflash2-vs-dflash.md) — причина не подменять DFlash n4 другим режимом и проверять длинный context.
- [LiveCodeBench](https://github.com/LiveCodeBench/LiveCodeBench), [BFCL](https://gorilla.cs.berkeley.edu/leaderboard.html), [IFEval](https://github.com/google-research/google-research/tree/master/instruction_following_eval), [MATH-500](https://huggingface.co/datasets/HuggingFaceH4/MATH-500), [AppWorld](https://github.com/StonyBrookNLP/appworld) — revisions/scorers закрепить перед выполнением.

External AppWorld проценты Mirai и ранее опубликованные GPU speeds хранить только в разделе external references. Они не являются измерениями A1/B1 на общем harness и не участвуют в выборе победителя этого run.
