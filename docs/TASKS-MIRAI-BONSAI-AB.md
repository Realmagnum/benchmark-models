# Комплексная задача: честный A/B Mirai S vs Bonsai 2 на RTX 4060 Ti

> Статус: **planned**  
> Приоритет: **высокий**  
> Контур: `srv-test`, RTX 4060 Ti 16 GB  
> Запрещённый контур: production Gemma на `:8089`  
> Связанные результаты: `docs/RESULTS/2026-09-21_bonsai2-pq2-benchmarks.md`, Bonsai C14  
> Основание: сравнить две low-bit реализации одной базы `Qwen3.8-27B` на одном evaluation harness.

## Цель

Получить воспроизводимое сравнение **Mirai S Qwen3.8-27B** и **Ternary-Bonsai-2-27B PQ2_0** на одной RTX 4060 Ti 16 GB, используя одинаковые datasets, prompts, API-клиент, parsing/evaluation и правила завершения.

Быстрый A/B-профиль:

1. `LiveCodeBench Lite` — 50 задач;
2. `BFCL v3 subset`;
3. `MATH-500`;
4. `IFEval`;
5. `AppWorld` — 50 задач.

Результат должен отвечать на практический вопрос для Hermes: какая модель лучше для coding, reasoning, instruction following и реального tool/agent loop при одинаковом локальном железе.

## Модели и рантаймы

### Bonsai 2

- HF: `prism-ml/Ternary-Bonsai-2-27B-gguf`;
- основной файл: `Ternary-Bonsai-2-27B-PQ2_0.gguf`;
- runtime: pinned PrismML `llama.cpp` build, не stock `llama.cpp`;
- baseline из C14: полностью GPU, около 13.2 GB VRAM на 260K real context, `LiveCodeBench Lite` 70% (35/50);
- для A/B использовать `-np 1`, Flash Attention, одинаковый KV-cache с Mirai;
- vision не входит в эту задачу.

### Mirai S

- GGUF: `alesha-pro/Qwen3.8-27B-S-mirai-GGUF`;
- runtime: `alesha-pro/llama.cpp-mirai-s`;
- требуется custom CUDA build с поддержкой Mirai tensor types;
- на RTX 3090 подтверждены 12 GB/128K с q4 KV; на RTX 4060 Ti перед quality run обязательно провести fit/smoke check;
- token embedding и возможные CPU-resident tensors должны быть явно зафиксированы в отчёте;
- MTP в первом A/B не использовать: сравниваем базовый decode/quality path, не разные speculative implementations.

## Жёсткие правила воспроизводимости

- Один и тот же хост, GPU, Windows/WSL2-контур и CUDA 12.x.
- Перед performance measurements: `nvidia-smi --lock-gpu-clocks=2800`.
- Одна модель загружается за раз; после каждого тестового семейства перезапускать server.
- Production endpoint `:8089` не трогать.
- Тестовый endpoint использовать на свободном порту, предпочтительно `:8110` для server harness или временный `:8095`; перед стартом проверить `health` и отсутствие чужого процесса.
- Не сравнивать результаты, если runtime, model revision, prompt template, sampling, token budget или evaluator отличаются.
- Сохранять exact model SHA256, runtime git commit, CUDA/driver version, CLI command, environment, start log и raw per-example outputs.
- Сохранять ошибки и timeout как данные, не удалять неудачные cases.
- Не публиковать ответы benchmark datasets в репозитории, если лицензия/правила набора это запрещают; в git хранить IDs, hashes, scores, metadata и агрегированные результаты.

## Единый harness

Создать адаптеры для двух OpenAI-compatible endpoints и общий runner:

```text
benchmark/
  cross_model_ab/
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

Требования к manifest:

- `run_id`, UTC timestamp;
- model name, HF repo/file, SHA256;
- runtime repo/commit;
- server URL/alias;
- GPU name, VRAM, driver, CUDA;
- sampling и reasoning parameters;
- dataset revision и subset;
- prompt/template version;
- timeout/retry policy;
- `seed` или `seed: null`, если backend не гарантирует deterministic sampling.

Runner должен:

1. проверить `/health` и `/v1/models`;
2. выполнить один фиксированный smoke prompt;
3. сохранить request/response/error для каждого case;
4. поддерживать resume по `case_id`;
5. не ретраить молча: retry count и причина должны попасть в результат;
6. считать score только отдельным pinned scorer;
7. строить comparison report только из raw result files;
8. завершаться non-zero при потере cases, нарушении schema или mismatched manifest.

## Фаза 0 — подготовка и калибровка

### 0.1 Зафиксировать исходное состояние

- проверить `git status`, ветку и текущий HEAD;
- проверить, что production `:8089` жив и не будет изменён;
- проверить RTX 4060 Ti, свободную VRAM, locked clocks и RAM;
- проверить локальные файлы моделей до скачивания;
- вычислить и сохранить SHA256 обоих GGUF;
- сохранить размеры файлов и GGUF metadata.

**Acceptance:** есть immutable run manifest и подтверждение изоляции production.

### 0.2 Собрать/проверить оба runtime

- Bonsai: использовать pinned PrismML binary/commit из C14;
- Mirai: собрать `llama.cpp-mirai-s` для `sm_89`, CUDA 12.x;
- записать `--version`/commit и compiler/toolkit;
- не смешивать бинарники и модели между runtime.

**Acceptance:** оба server запускаются и отвечают одинаковому smoke API.

### 0.3 Подобрать безопасный общий режим

Стартовый профиль:

```text
-np 1
-fa on
-ctk q4_0
-ctv q4_0
-c 32768
-b 1024
-ub 512 или runtime-specific безопасное значение
```

- для Bonsai проверить `PQ2_0` full-GPU;
- для Mirai проверить `-ngl 99` и фактический VRAM;
- если Mirai не помещается, подобрать документированный fit/offload, но сравнение пометить как hybrid и отдельно не смешивать с full-GPU Bonsai;
- MTP отключить.

**Acceptance:** оба режима держат 16 GB limit с запасом минимум 0.5 GB под runtime buffers и проходят 3 одинаковых smoke prompts.

## Фаза 1 — минимальные sanity checks

До benchmark suite на каждой модели выполнить:

- 10 коротких general prompts;
- 10 coding prompts;
- 5 strict JSON prompts;
- 5 tool-call prompts;
- thinking on и off;
- 2 follow-up запроса с prompt cache;
- один длинный prompt на 16K/32K.

Проверить:

- отсутствие gibberish/repetition;
- stop tokens;
- валидность JSON;
- OpenAI response schema;
- tool-call parsing;
- стабильность после перезапуска.

**Acceptance:** нет блокирующего runtime дефекта; все расхождения зафиксированы до quality run.

## Фаза 2 — LiveCodeBench Lite, 50 задач

### Dataset

- использовать тот же набор из C14: 50 задач;
- зафиксировать exact IDs и dataset revision;
- не менять тесты между моделями;
- сохранить адаптированный evaluator и language/runtime constraints.

### Protocol

- одинаковый user prompt;
- одинаковый chat template;
- одинаковый reasoning mode и `max_completion_tokens`;
- одинаковые temperature/top-p/top-k/min-p;
- temperature sampling — минимум 3 seeds, если время позволяет; основной smoke pass — seed из manifest;
- code execution sandbox одинаковый для обеих моделей;
- timeout и retry policy одинаковые;
- pass@1, compile error, timeout и per-case output сохранять отдельно.

### Артефакты

```text
benchmark/cross_model_ab/results/<run_id>/livecodebench/
  manifest.json
  cases.jsonl
  raw/
  scores.json
  report.md
```

**Acceptance:** score и per-case diff для всех 50 cases; сравнение с C14 `35/50` только как внешний ориентир, не как смешанный run.

## Фаза 3 — BFCL v3 subset

### Subset selection

Выбрать небольшой, но покрывающий основные режимы subset:

- single function call;
- multiple functions;
- parallel calls;
- nested/complex arguments;
- irrelevant tool selection;
- multi-turn/tool-round-trip;
- strict JSON/function argument cases.

Зафиксировать список IDs и размер subset до первого запуска. Рекомендуемый старт — 100–200 cases; полный v3 не нужен в первой итерации.

### Protocol

- использовать один OpenAI-compatible tool schema;
- один parser/scorer для обеих моделей;
- отдельные режимы `thinking_off` и одинаково ограниченный `thinking_on` только если оба runtime корректно возвращают tool calls;
- не считать текстовое описание tool call успешным без валидного structured call;
- сохранять malformed JSON, unknown function, invalid args и timeout как отдельные failure classes.

### Артефакты

```text
.../bfcl_v3_subset/
  subset.json
  manifest.json
  cases.jsonl
  raw/
  scores.json
  failure-taxonomy.json
  report.md
```

**Acceptance:** score по общей методике и breakdown по failure classes; опубликованный Bonsai `74.92` использовать только как external reference.

## Фаза 4 — MATH-500

- взять exact MATH-500 dataset revision;
- использовать одинаковый prompt wrapper и answer extraction;
- reasoning budget зафиксировать явно;
- нормализовать `\\boxed{}`, LaTeX, единицы и финальный answer по одному scorer;
- сохранять raw reasoning/answer, но в git отправлять только metadata и aggregate, если dataset policy запрещает outputs.

Рекомендуемый первый проход: полный 500 cases, один seed. При сильной разнице — повторить только disputed/failed cases с вторым seed.

**Acceptance:** accuracy, invalid extraction count, timeout count, per-category score и confidence interval.

## Фаза 5 — IFEval

- использовать pinned IFEval version;
- запускать одинаковым API client;
- не менять system prompt между моделями;
- применить официальный instruction-following scorer;
- сохранять strict/loose metrics, если scorer их предоставляет;
- отдельно фиксировать случаи, где thinking trace попадает в answer.

**Acceptance:** aggregate score, strict/loose breakdown, failure examples by instruction type.

## Фаза 6 — AppWorld, 50 задач

### Принцип

AppWorld — главный тест для Hermes: stateful tool loop, API calls, interactive coding и проверка состояния мира. Нельзя заменять его простым function-call smoke test.

### Подготовка

- использовать официальный AppWorld release и pinned `appworld`/`appworld-agents` revision;
- проверить local engine/data installation;
- выбрать и зафиксировать 50 task IDs: stratified sample по difficulty, number of APIs/apps и task type;
- не показывать агенту ground truth;
- подключить общий OpenAI-compatible model adapter;
- использовать одинаковый agent policy, tool schema, max rounds, timeout, retry и completion rule.

### Pilot before full 50

Сначала прогнать 5 задач на каждой модели:

- проверить API/tool round-trip;
- проверить кодирование arguments;
- проверить completion call;
- проверить state evaluation;
- оценить среднее число output tokens и wall time;
- убедиться, что ошибки модели не маскируются harness retry.

Только после успешного pilot запускать оставшиеся 45.

### Metrics

- task success;
- exact evaluator score;
- partial/state score, если доступен;
- number of turns/tool calls;
- generated tokens;
- wall time;
- timeout/crash;
- invalid tool call;
- retries;
- failure category.

**Acceptance:** score по одинаковым 50 task IDs, per-task comparison, confidence interval/paired bootstrap, failure taxonomy и raw trace index. Mirai published AppWorld `57.9%` не считать прямым baseline без совпадения task split/protocol.

## Единый timing protocol

Для каждого benchmark:

1. зафиксировать GPU clocks;
2. остановить предыдущий server;
3. запустить одну модель;
4. дождаться health и прогреть одним неучитываемым запросом;
5. проверить VRAM idle/peak;
6. прогнать dataset с одним worker, если benchmark не требует параллельности;
7. сохранить wall time и generated tokens;
8. остановить server и очистить GPU;
9. повторить для второй модели;
10. только после этого считать paired comparison.

Не использовать throughput разных benchmark runs как quality proxy. Для каждой модели отдельно замерить `pp512`, `tg128`, steady-state latency и wall time suite.

## Оценка времени

Предварительная оценка для RTX 4060 Ti 16 GB, без MTP:

| Этап | Одна модель | Обе модели |
|---|---:|---:|
| Фаза 0–1 | 1–3 ч | 2–6 ч |
| LiveCodeBench Lite 50 | 2–8 ч | 4–16 ч |
| BFCL subset 100–200 | 2–8 ч | 4–16 ч |
| MATH-500 | 2–8 ч | 4–16 ч |
| IFEval | 1–4 ч | 2–8 ч |
| AppWorld 50 | 4–16 ч | 8–32 ч |
| **Итого с повторами/перезапусками** | **12–47 ч** | **24–94 ч** |

Фактическое время считать из manifest: `wall_seconds`, `generated_tokens`, `cases_completed`, `retries`, `timeouts`. Не обещать срок по одному `tok/s`.

## Отчётность

Создать:

```text
docs/RESULTS/YYYY-MM-DD_mirai-vs-bonsai2-ab.md
benchmark/cross_model_ab/results/<run_id>/comparison.json
benchmark/cross_model_ab/results/<run_id>/comparison.md
```

Отчёт обязан содержать:

- exact models/files/SHA256;
- exact runtime commits;
- hardware/CUDA/driver/clocks;
- command lines;
- sampling/template/reasoning settings;
- dataset revisions and selected IDs;
- per-benchmark score and uncertainty;
- paired per-case differences;
- wall time and token counts;
- failures and exclusions with reasons;
- comparison with published Bonsai/Mirai figures, clearly labelled as external/non-identical;
- final recommendation limited to evidence from this run.

Дополнить:

- `docs/FINDINGS.md` — только после завершения и review результатов;
- `docs/SUMMARY.md` — краткая строка по decision;
- `docs/LOG-autonomous.md` — старт, промежуточные checkpoints, failures и completion.

## Критерии завершения

Задача считается выполненной только когда:

- обе модели прошли Фазы 0–1;
- минимум 4 из 5 quality suites завершены на обеих моделях;
- AppWorld завершён на одинаковых 50 task IDs или явно объявлен blocked с конкретной причиной;
- raw outputs/manifest/results сохранены без dataset leakage;
- все scores пересчитаны из raw outputs pinned scorer-ом;
- отчёт содержит uncertainty и limitations;
- `docs/FINDINGS.md` не смешивает external figures с новым A/B;
- изменения закоммичены и pushed в `origin/main` с префиксом `watchdog:` после каждого значимого шага.

## План коммитов

1. `watchdog: add Mirai vs Bonsai A/B harness manifest and task plan`
2. `watchdog: pin model/runtime/dataset manifests`
3. `watchdog: record runtime smoke results`
4. `watchdog: record LiveCodeBench and BFCL results`
5. `watchdog: record MATH-500 and IFEval results`
6. `watchdog: record AppWorld pilot and 50-task results`
7. `watchdog: publish cross-model comparison and findings`

## Внешние ссылки

- Mirai S: <https://huggingface.co/trymirai/Qwen3.8-27B-S-experimental>
- Mirai GGUF port: <https://huggingface.co/alesha-pro/Qwen3.8-27B-S-mirai-GGUF>
- Bonsai 2 GGUF: <https://huggingface.co/prism-ml/Ternary-Bonsai-2-27B-gguf>
- Bonsai demo/runtime: <https://github.com/PrismML-Eng/Bonsai-demo>
- AppWorld: <https://github.com/StonyBrookNLP/appworld>
- LiveCodeBench: <https://github.com/LiveCodeBench/LiveCodeBench>
- BFCL: <https://gorilla.cs.berkeley.edu/leaderboard.html>
