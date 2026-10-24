# <ID> — <тема / модель> (<дата>)

**Статус:** planned / partial / blocked / passed / failed / superseded
**Вопрос и гипотеза:**
**Критерии до запуска:**
**Manifest:** `experiments/<ID>/manifest.yaml`
**Raw evidence:** `D:\AI\evidence\benchmark-models\<ID>\<run-id>`

## Входы и среда

| Элемент | ID / revision | Canonical path | SHA-256 / версия |
|---|---|---|---|
| Target | | `D:\AI\models\...` | |
| Draft/mmproj (если есть) | | `D:\AI\models\...` | |
| Runtime executable | | `D:\AI\runtimes\...` | |
| Host / driver / CUDA | | | |
| Prompts / datasets / tokenizer | | | |

Указать точный серверный command line (секреты удалить), seed, sampling, slots, KV, fit/offload, batch, GPU-clock policy и переменные, которые менялись.

## Gate status

| Gate | Статус | Evidence / причина пропуска |
|---|---|---|
| Artifact + compatibility smoke | | |
| Correctness / tool / SSE (если применимо) | | |
| Context capacity + retrieval | | |
| Matched performance | | |
| Quality suites | | |
| Stability / concurrency | | |

## Метрики по каждому повтору

| Run | Context allocated / actual prompt tokens | Cold load | TTFT | Prefill tok/s | Decode tok/s | VRAM peak | RAM peak | Output tokens / wall time | Failures |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| | | | | | | | | | |

Для context ladder укажи retrieval needle positions/depth, prompt/output tokens и корректность отдельно; для speculation — draft type, `n-max`, acceptance/fallback. Представь все измеренные повторы, затем медиану/разброс; не выбирать лучший run молча.

## Качество

| Suite / version | N completed / N total | Pass rate / score | Failure classes | Evidence |
|---|---:|---:|---|---|
| | | | | |

## Вывод и ограничения

- **Результат по критериям:**
- **Что изменилось относительно matched baseline:**
- **Что не измерено / блокеры:**
- **Вывод применим только к:** target/draft, runtime commit, CUDA, KV, context, workload.
- **Следующее решение / задача:**

После заполнения: обновить `docs/TASKS.md`, одну строку в `docs/RESULTS/README.md` и обобщаемый вывод в `docs/FINDINGS.md`.
