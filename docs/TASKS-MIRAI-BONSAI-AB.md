# Комплексная задача: честный A/B Mirai S vs Bonsai 2 на RTX 4060 Ti

> Статус: **planned**  
> Приоритет: **высокий**  
> Контур: `srv-test`, RTX 4060 Ti 16 GB  
> Production: endpoint `:8089` не трогать  
> Связанный внешний материал: Mirai Labs AppWorld run, опубликованный в посте `t.me/fuckup_files/1054` и на графиках автора Mirai-порта.

## Цель

Получить воспроизводимое сравнение `Mirai S Qwen3.8-27B` и `Ternary-Bonsai-2-27B PQ2_0` на одной RTX 4060 Ti 16 GB, используя одинаковые datasets, task manifests, prompts, API-клиент, parsing/evaluation и правила завершения.

Быстрый A/B-профиль:

1. `LiveCodeBench Lite` — 50 задач;
2. `BFCL v3 subset`;
3. `MATH-500`;
4. `IFEval`;
5. `AppWorld` — 50 задач.

Практический вопрос: какая модель лучше для coding, reasoning, instruction following и реального tool/agent loop в Hermes при одинаковом локальном железе.

## Новые внешние данные Mirai, которые нужно учитывать отдельно

Внешний материал Mirai Labs сообщает о запуске `Mirai S` в специализированном fork `llama.cpp`:

- RTX 3090, 300 W;
- `128K`, `q4_0 KV`: пик около `11.3 GB`, около `39.7–40 tok/s` в новом чате;
- `74K`, `q8_0 KV`: пик около `11.1 GB`, около `40 tok/s`;
- decode на глубине `62K`: около `34.6–34.9 tok/s`;
- decode на `117K`: около `30.4 tok/s`;
- prefill prompt `6.9K`: около `1008–1009 tok/s`;
- `128K`, `q8 KV` + MTP на 16 GB: пик около `14.6 GB`, около `85 tok/s` на code и `57 tok/s` на prose;
- опубликованное ускорение fork-а на длинном контексте: `27.9 -> 35.2 tok/s` на 64K и около `+11%` prefill;
- vision encoder запускается на CPU, что почти не расходует VRAM, но увеличивает latency image encoding;
- GGUF содержит Mirai compressed codes без обычной переквантизации; для запуска нужен fork `alesha-pro/llama.cpp-mirai-s`.

Эти цифры — внешний runtime/performance reference на RTX 3090. Они не являются результатом нашего A/B на RTX 4060 Ti и не должны попадать в итоговую quality-таблицу как измерения Bonsai/Mirai на одном harness.

### Внешний AppWorld reference

В том же материале приведён redraw данных Mirai Labs:

- AppWorld: `80` задач;
- `3` попытки на задачу;
- Mirai S, `2.4 bpw`: `57.9%` задач;
- bf16 teacher: `55.8%`;
- на hardest subset из `34` задач: Mirai S `52.9%`, teacher `41.2%`;
- также показаны другие low-bit baselines, включая Bonsai 2 около `33.3%` и ещё один baseline около `10.8%`.

Это только **reported external result**: график перерисован из данных Mirai Labs. До получения exact task IDs, AppWorld revision, agent scaffold, prompt, tool schema, sampling, retry policy и raw traces нельзя считать его независимым или напрямую сопоставимым с нашим Bonsai run.

В собственной серии обязательно считать отдельно:

- `pass@1` — успех первой попытки;
- `pass@3` — успех хотя бы одной из трёх попыток;
- среднюю долю успешных попыток;
- `all-3 success` — задача успешна во всех трёх попытках;
- `state-check success`;
- paired task-level outcomes и discordant pairs.

## Модели и runtime

### Bonsai 2

- HF: `prism-ml/Ternary-Bonsai-2-27B-gguf`;
- основной artifact: `Ternary-Bonsai-2-27B-PQ2_0.gguf`;
- runtime: pinned PrismML build/commit, не stock `llama.cpp`;
- предпочтительный режим: `-np 1`, Flash Attention, одинаковый KV-cache с Mirai;
- vision в быстрый A/B не включать;
- внешний Bonsai AppWorld score не считать подтверждённым A/B, пока не проверены exact protocol и artifact.

### Mirai S

- GGUF: `alesha-pro/Qwen3.8-27B-S-mirai-GGUF`;
- runtime: `alesha-pro/llama.cpp-mirai-s`;
- custom CUDA build с поддержкой Mirai tensor types;
- в model card указано, что token embedding около `2.5 GB` остаётся в system RAM, а около `7.8 GB` весов идут на GPU;
- на RTX 3090 подтверждены `128K q4 KV` и `74K q8 KV`; на RTX 4060 Ti перед quality run нужен отдельный fit/smoke check;
- MTP в основном сопоставимом A/B не использовать; сделать его отдельным practical-performance режимом;
- vision не включать в текстовый quality profile; CPU `mmproj` проверять отдельным smoke test.

## Жёсткие правила воспроизводимости

- Один хост и одна GPU для обеих моделей: RTX 4060 Ti 16 GB.
- Одна модель загружается за раз; между benchmark families перезапускать server.
- Production endpoint `:8089` не трогать.
- Тестовый endpoint — свободный порт, предпочтительно `:8110` или временный `:8095`; перед стартом проверить health и отсутствие чужого процесса.
- Для quality-серии одинаковые: model API, chat template, system prompt, thinking mode, reasoning budget, temperature, top-p, top-k, min-p, max output tokens, seed policy, stop conditions, tool schema, timeout, retry policy и evaluator.
- Отдельно запускать два профиля, не смешивать их в одну таблицу:
  1. `strict-comparable`: одинаковый seed/минимальный reasoning budget, предпочтительно pass@1;
  2. `practical-agentic`: одинаковый большой budget и до 3 попыток, с pass@1/pass@3/all-3.
- Сохранять exact model SHA256, runtime git commit, CUDA/driver, CLI command, environment, server log и raw per-example outputs.
- Ошибки, malformed output, timeout и retries сохранять как данные; ничего не удалять молча.
- В git не класть тексты benchmark-задач и ответы, если это запрещено лицензией. Хранить IDs, manifests, hashes, scores и metadata.

## Единый harness

Создать:

```text
experiments/cross_model_ab/
  README.md
  config.yaml
  client.py
  manifest.py
  run_suite.py
  normalize.py
  score.py
  report.py
  adapters/
    openai_chat.py
    appworld.py
  schemas/
    run-manifest.schema.json
    result.schema.json
```

Manifest каждого run должен содержать:

- `run_id`, UTC timestamp;
- model ID, HF repo/file, SHA256;
- runtime repo/commit и build flags;
- server URL/alias;
- GPU, VRAM, driver, CUDA, clocks;
- context, KV type, batch/ubatch, `-np`;
- sampling/reasoning/tool parameters;
- dataset revision, subset и exact task IDs;
- prompt/template version;
- timeout/retry policy;
- seed или `null`, если backend не гарантирует determinism.

Runner обязан:

1. проверить `/health` и `/v1/models`;
2. выполнить фиксированный smoke prompt;
3. сохранять request/response/error для каждого case;
4. поддерживать resume по `case_id` и `(case_id, attempt)`;
5. явно записывать retry count и причину retry;
6. считать scores отдельным pinned scorer;
7. строить comparison report только из raw results;
8. завершаться non-zero при потере cases, schema violation или mismatched manifest.

## Фаза 0 — инвентаризация и калибровка

1. Проверить `git status`, ветку и HEAD.
2. Проверить, что production `:8089` жив и не будет изменён.
3. Зафиксировать GPU, свободную VRAM, RAM, driver, CUDA и clocks.
4. Проверить/скачать оба model artifacts.
5. Вычислить SHA256 файлов и сохранить GGUF metadata.
6. Собрать Bonsai и Mirai из pinned commits.
7. Записать `--version`, compiler, CUDA toolkit и build flags.
8. Выполнить короткий throughput run: `pp512`, `tg128`, steady-state latency.

Стартовый безопасный профиль:

```text
-np 1
-fa on
-ctk q4_0
-ctv q4_0
-c 32768
-b 1024
-ub 512 или runtime-specific safe value
```

Для Mirai отдельно проверить 64K/128K fit; если используется CPU offload, явно пометить run как hybrid. MTP отключить в strict-comparable.

**Acceptance:** оба runtime запускаются, отвечают одинаковым smoke API, удерживают 16 GB limit с запасом и имеют immutable manifests.

## Фаза 1 — sanity checks

На каждой модели:

- 10 general prompts;
- 10 coding prompts;
- 5 strict JSON prompts;
- 5 tool-call prompts;
- thinking on/off;
- 2 follow-up запроса с prompt cache;
- длинные prompts на 16K и 32K.

Проверить gibberish/repetition, stop tokens, JSON schema, tool-call parsing, OpenAI response shape и стабильность после перезапуска.

## Фаза 2 — LiveCodeBench Lite, 50 задач

- Использовать exact 50 task IDs из pinned manifest.
- Одинаковые user prompts, template, reasoning mode, max output, sampling и seed policy.
- Одинаковый code execution sandbox.
- Считать pass@1, compile error, timeout, invalid output и per-case output.
- При stochastic profile — минимум 3 seeds; основной smoke pass может быть одним seed.
- В отчёте отдельно указывать языки и runtime constraints.

Acceptance: score и per-case diff для всех 50 cases; внешний Bonsai `35/50` использовать только как external reference.

## Фаза 3 — BFCL v3 subset

Зафиксировать manifest до запуска. Subset должен покрывать:

- single function call;
- multiple functions;
- parallel calls;
- nested/complex arguments;
- irrelevant tool selection;
- multi-turn round-trip;
- strict JSON/function arguments.

Рекомендуемый размер: 100–200 cases.

Считать отдельно:

- valid structured tool call;
- correct function selection;
- valid arguments;
- malformed JSON;
- unknown function;
- invalid arguments;
- timeout;
- retry count.

Не считать текстовое описание вызова успешным structured tool call.

## Фаза 4 — MATH-500

- Exact dataset revision.
- Один prompt wrapper и один answer extractor.
- Явно зафиксированный reasoning budget.
- Единая нормализация `\\boxed{}`, LaTeX и финального ответа.
- Accuracy, invalid extraction, timeout, per-category score и confidence interval.

## Фаза 5 — IFEval

- Pinned IFEval version.
- Одинаковый system prompt и API client.
- Official scorer.
- Strict/loose metrics, если доступны.
- Отдельно фиксировать leakage of thinking trace в answer.

## Фаза 6 — AppWorld, 50 задач

AppWorld — основной practical-agent benchmark: stateful tool loop, API calls, interactive coding и state evaluation. Его нельзя заменять BFCL smoke test.

### Dataset and pilot

- Использовать pinned `appworld`/`appworld-agents` revisions.
- Выбрать и зафиксировать 50 task IDs, stratified по difficulty, числу API/apps и task type.
- Агенту не показывать ground truth.
- Для обеих моделей использовать один adapter, agent policy, tool schema, max rounds, timeout, retry и completion rule.
- Сначала pilot на 5 задачах для каждой модели.
- После успешного pilot выполнить оставшиеся 45.

### Обязательные режимы

#### Strict comparable

- одна попытка (`pass@1`);
- одинаковые seed/sampling/reasoning settings;
- одинаковый tool budget;
- без MTP, если MTP не используется одинаково обеими моделями.

#### Practical agentic

- 3 попытки на задачу;
- одинаковый max wall-clock budget;
- одинаковый retry policy;
- считать `pass@1`, `pass@3`, mean attempt success, `all-3 success` и state-check success.

### Metrics

- task success;
- exact evaluator score;
- state/partial score;
- turns/tool calls;
- generated tokens;
- wall time;
- timeout/crash;
- invalid tool call;
- retries;
- failure category;
- per-task paired outcome.

Обязательно построить contingency table:

```text
Mirai win / Bonsai loss
Bonsai win / Mirai loss
both win
both loss
```

Reported Mirai Labs `57.9%` на 80 задачах × 3 попытки и `52.9%` на hardest 34 сохранять только в разделе `External references`; не смешивать с нашим 50-task run.

## Единый timing protocol

Для каждой модели:

1. зафиксировать clocks;
2. остановить предыдущий server;
3. запустить только одну модель;
4. дождаться health;
5. выполнить warm-up;
6. измерить idle/peak VRAM;
7. прогнать suite;
8. сохранить wall time, generated tokens, retries и timeouts;
9. остановить server и очистить GPU;
10. повторить для второй модели.

Throughput не использовать как quality proxy. Performance report должен отдельно показывать `pp512`, `tg128`, latency at context depth и wall time suite.

## Время и ресурс

Предварительно для RTX 4060 Ti 16 GB:

| Этап | Обе модели |
|---|---:|
| runtime/smoke | 2–6 ч |
| LiveCodeBench Lite 50 | 4–16 ч |
| BFCL 100–200 | 4–16 ч |
| MATH-500 | 4–16 ч |
| IFEval | 2–8 ч |
| AppWorld 50, strict | 8–24 ч |
| AppWorld 50, 3 attempts | 16–48 ч |
| **Итого с повторами** | **36–134 ч** |

Это wall-clock budget, а не обещание срока. Фактическое время считать по `wall_seconds`, `generated_tokens`, `cases_completed`, `attempts`, `retries` и `timeouts`.

## Артефакты и отчёт

Создать:

```text
experiments/cross_model_ab/results/<run_id>/
  config.json
  manifest/
  raw/<model>/<benchmark>/
  scores/<model>/<benchmark>.json
  metrics.json
  comparison.json
  comparison.md

docs/RESULTS/YYYY-MM-DD_mirai-vs-bonsai2-ab.md
```

Отчёт обязан содержать:

- exact model files/SHA256;
- runtime commits/build flags;
- hardware/CUDA/driver/clocks;
- command lines;
- template/sampling/reasoning/tool settings;
- dataset revisions и exact IDs;
- per-benchmark scores и uncertainty;
- paired per-case differences;
- wall time, tokens и VRAM/RAM;
- failures/exclusions с причинами;
- external Mirai/Bonsai figures в отдельном разделе;
- итоговую рекомендацию только по evidence собственного run.

## Критерии завершения

- обе модели прошли Фазы 0–1;
- минимум 4 из 5 quality suites завершены на обеих моделях;
- AppWorld завершён на одинаковых 50 task IDs либо объявлен blocked с конкретной причиной;
- AppWorld содержит как минимум strict `pass@1`, а при practical run — `pass@3` и `all-3`;
- raw outputs, manifests и results сохранены без dataset leakage;
- scores пересчитаны pinned scorer-ом;
- report содержит uncertainty, paired outcomes и limitations;
- external published scores не смешаны с новым A/B;
- изменения закоммичены и pushed в `origin/main` с префиксом `watchdog:`.

## План коммитов

1. `watchdog: add Mirai vs Bonsai A/B harness manifest and task plan`
2. `watchdog: pin model/runtime/dataset manifests`
3. `watchdog: record runtime smoke results`
4. `watchdog: record LiveCodeBench and BFCL results`
5. `watchdog: record MATH-500 and IFEval results`
6. `watchdog: record AppWorld pilot and 50-task results`
7. `watchdog: publish cross-model comparison and findings`

## Источники

- Mirai S model card: <https://huggingface.co/alesha-pro/Qwen3.8-27B-S-mirai-GGUF>
- Mirai runtime fork: <https://github.com/alesha-pro/llama.cpp-mirai-s>
- Mirai original model: <https://huggingface.co/trymirai/Qwen3.8-27B-S-experimental>
- Bonsai 2 GGUF: <https://huggingface.co/prism-ml/Ternary-Bonsai-2-27B-gguf>
- Bonsai runtime/demo: <https://github.com/PrismML-Eng/Bonsai-demo>
- AppWorld: <https://github.com/StonyBrookNLP/appworld>
- LiveCodeBench: <https://github.com/LiveCodeBench/LiveCodeBench>
- BFCL: <https://gorilla.cs.berkeley.edu/leaderboard.html>
- External Mirai material: <https://t.me/fuckup_files/1054>
