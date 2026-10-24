# Методика оценки локальных моделей

Эта страница задаёт методические принципы, а не универсальную команду запуска. Для новых сравнений применяй [жизненный цикл эксперимента](EXPERIMENT_WORKFLOW.md); перед GPU-запуском — [регламент стенда](SRVTEST_GUIDE.md), [совместимость](RIG.md), открытые ограничения [TASKS](TASKS.md), текущие условные выводы [FINDINGS](FINDINGS.md) и [отчёты](RESULTS/README.md).

## Что оптимизируем

При выборе локальной конфигурации приоритеты такие:

1. Максимальный устойчивый полезный контекст с проверенной correctness и без усечения/OOM.
2. Скорость prefill и decode на коротком, среднем и реально заполненном длинном контексте; отдельно cache reuse.
3. Качество на задачах, которые отражают предполагаемое использование.

Не своди всё к одному tokens/s: PP, TTFT, новый decode, cache hit и время до успешного результата — разные величины. Для speculative decoding дополнительно записывай acceptance и target/model compatibility. Число `-c` — выделенная ёмкость, а не доказательство заполнения контекста.

## Сопоставимый эксперимент

- Определи один вопрос, гипотезу, изменяемую переменную, контроль и критерии остановки до запуска.
- Фиксируй target/draft artifact IDs и SHA-256, tokenizer/prompt/dataset revisions, runtime commit и SHA-256 исполняемого файла, CUDA/driver, все параметры запуска, sampling/seed, slot count, фактические tokens и GPU clock.
- Если сравниваются runtime/configuration variants, используй тот же target, harness, prompts, output budget, context/KV/offload, temperature, warmup, repeats и порядок запуска. Меняй только объявленный фактор.
- Разделяй cold load, warm load, prefill, TTFT, short decode, long-context decode и cached follow-up. Храни каждую повторную точку, а не только лучший результат; сообщай медиану/диапазон и число повторов.
- До каждого режима очищай состояние, которое меняет результат (KV cache, model residency, другой GPU процесс); если его нельзя сбросить — отмечай как ограничение и отделяй от cold run.
- Для контекстных тестов измеряй actual prompt tokens тем же tokenizer, указывай глубину и позиции фактов, долю заполнения, число выходных токенов. Retrieval/NIAH — проверка хранения/извлечения, не общий benchmark качества.
- Результаты разных моделей/форков/квантов сравнивай только как end-user workloads или paired matched-run; не называй их чистым эффектом runtime.

## Последовательность гейтов

1. **Артефакты и intake:** найти существующие файлы в `D:\AI\models`; проверить путь по `catalog_models.yaml`, provenance/revision/hash и наличие нужной runtime-функции. Не скачивать второй экземпляр из-за изменившегося имени в источнике.
2. **Compatibility smoke:** загрузка exact artifacts; короткая генерация; API/structured output; tool/SSE проверять только если они относятся к задаче. Сохранять stdout/stderr. При mismatch, fallback или некорректном завершении остановиться и не публиковать скорость как итог.
3. **Базовые метрики:** один cold start и не менее трёх измеряемых коротких повторов, если стоимость позволяет; отдельный prefill/decode workload. Перед matched-series выполнить baseline и candidate в одинаковых условиях.
4. **Контекстная ёмкость и скорость:** начинать с малого фактического prompt, затем по заранее заданной лестнице; на каждой точке проверить корректность retrieval до замера длинного decode. Фиксировать startup, peak VRAM/RAM, фактический контекст, TTFT, PP, TG, wall time и failures.
5. **Качество:** запускать только после прохождения compatibility/capacity gates. Использовать закреплённые версии benchmark suites и checker; давать per-case результаты, а не только агрегат. Различать task correctness, tool-call validity, coding pass rate, language, refusal и long-context retrieval.
6. **Стабильность/слоты:** отдельная серия с реальными одновременными запросами, фиксированной загрузкой и длительностью. Два выделенных слота и пара запросов не доказывают устойчивую параллельную генерацию.
7. **Завершение:** сохранить raw evidence вне Git, заполнить run manifest и компактный report, указать пропущенные этапы, status и reproducibility. Условия выводов остаются привязаны к точным входам.

## Интерпретация

- Не переносить «оптимум» `MTP n`, DFlash block, KV type, fit/offload, batch или CUDA на другой target/runtime/context без проверки. В репозитории есть примеры, где ranking меняется с глубиной контекста.
- Измерения при одинаковом hardware load и GPU-clock policy обязательны для decode сравнения. Не менять clocks между сторонами и вернуть первоначальный режим по [SRVTEST_GUIDE](SRVTEST_GUIDE.md).
- Рекламный benchmark / single run / короткий smoke — это evidence своего уровня, не независимая оценка frontier-модели и не production acceptance.
- Новый вывод в `FINDINGS.md` должен содержать дату, область применимости, направление эффекта, критические ограничения и ссылку на исходный отчёт/evidence. Не переписывай старые результаты: помечай их историческими, если новое измерение уточнило рекомендацию.

## Legacy runner

`scripts/evaluate_model.py` и `archive_legacy/` — не эталон этой методики. Текущий `evaluate_model.py` запускает короткие smoke-вопросы, скрывает server logs и затем вызывает `llama-bench` с несопоставимыми параметрами; до отдельного исправления он не годится для численного model/runtime ranking. Его наличие и `--help` не заменяют план, matched run или raw evidence.
