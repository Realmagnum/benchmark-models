# План: единое хранилище моделей `D:\AI`

**Статус:** завершена для централизации файлов и operational paths (2026-10-23); hash/license provenance остаётся отдельной задачей каталога.  
**Дата:** 2026-10-22.  
**Прогресс:** [первая волна и оставшиеся этапы](RESULTS/2026-10-22_ai-storage-migration.md).
**Назначение:** подготовить безопасную миграцию локальных весов, зависимых артефактов и runtime bundles в единое пространство, не нарушив активные маршруты и воспроизводимость бенчмарков.

Фактическое завершение и оговорки: [итоговый отчёт](RESULTS/2026-10-22_ai-storage-migration.md). Модели и runtime bundles централизованы в `D:\AI`; активные конфигурации используют канонические пути. Старые приложениям нужные корни оставлены как NTFS junctions, а отдельные совместимые hardlink-имена не считаются второй копией данных. Исходные Git/build деревья не переносились и не удалялись.

## Решение и границы

- `D:\AI` — единственный канонический источник моделей и сопутствующих им файлов.
- `D:\!Projects\benchmark-models\catalog_models.yaml` — единый логический реестр моделей, зависимостей, местоположений, статусов и evidence.
- `benchmark-models` содержит только исходный код, документацию, малые manifests и краткие отчёты. Веса, runtime bundles, большие логи, raw SSE и большие датасеты в репозиторий не помещаются.
- Этот план не разрешает остановку рабочих сервисов, перенос или удаление файлов без проверки активных потребителей и целостности. Нельзя считать два файла дублями только по имени, размеру или дате.

## Целевая структура

```text
D:\AI\
  models\                 # GGUF, NInfer, safetensors и шардированные веса
  drafts\                 # DFlash/MTP и иные отдельные draft-артефакты
  projectors\             # mmproj и vision-энкодеры
  control-vectors\        # control/refusal vectors и adapters
  runtimes\               # готовые runtime bundles, DLL и build receipts
  manifests\              # source/revision/hash/license/provenance
  evidence\               # raw runs, SSE, telemetry и крупные логи
  staging\                # временная зона миграции; не используется launch-скриптами

D:\!Projects\benchmark-models\
  catalog_models.yaml      # реестр, не копия весов
  docs\runtimes\          # README по скачиванию, сборке и настройкам runtime
  docs\RESULTS\           # краткие отчёты и ссылки на D:\AI\evidence
  scripts\                 # runners без жёстко заданных старых model paths
```

Допускается хранить несколько файлов одной модели, если они отличаются квантом, revision, назначением или форматом. Например, GGUF target, DFlash draft и mmproj — независимые артефакты, а не дубликаты.

## Реестр

Каждая запись `catalog_models.yaml` должна содержать как минимум:

```yaml
schema: 1
roots:
  ai: D:\AI
  models: D:\AI\models
  runtimes: D:\AI\runtimes
  evidence: D:\AI\evidence

artifacts:
  - id: sage-a15-iq3s-exps-down4
    family: Sage-A1.5
    kind: model                  # model|draft|projector|control-vector|runtime
    format: gguf
    path: models\Sage-A1.5\iq3s-exps-down4\model.gguf
    sha256: pending
    source:
      repository: pending
      revision: pending
    status: smoke-passed          # candidate|prepared|smoke-passed|long-context-verified|agent-verified|production|historical|rejected
    dependencies: []
    consumers:
      - llama-swap:sage-a15-fast-16k
    evidence:
      - D:\AI\evidence\sage-a15\2026-10-22
```

Для каждой модели реестр должен отдельно перечислять weights, draft, projector, control vector, tokenizer/config, runtime и evidence. Поля `sha256` и `source.revision` до проверки отмечаются `pending`, а не выдумываются.

## Последовательность работ

### 0. Инвентаризация и защита

1. Снять read-only inventory всех текущих model roots: `D:\LMStudio\models`, project-local `models`, `llama-swap\models`, Mirai, Saluki, Strata и QNS data roots.
2. Для каждого файла записать исходный путь, размер, SHA-256, file ID/hardlink status, upstream source, лицензии, зависимость и известные consumers.
3. Перед каждой волной сверять llama-swap `/running`, маршруты и standalone runtime processes. Активный путь не менять до успешного теста нового пути.
4. Отдельно классифицировать потенциальные дубли. Одинаковый размер или timestamp не служит доказательством дедупликации.

### 1. Создание канонических папок и реестра

1. Создать структуру `D:\AI` и пустой `catalog_models.yaml` без изменения launcher-скриптов.
2. Внести все обнаруженные артефакты со старыми путями в поле инвентаризации и будущими canonical paths в поле `path`.
3. Сначала зарегистрировать активные семейства: Sage, QNS, Mirai, Saluki и Strata. Затем Qwen3.6, Bonsai, Gemma и исторические кандидаты. Audio-модели регистрировать с отдельной modality, не смешивая их с LLM quality claims.

### 2. Миграция одной модельной семьи

Для каждой семьи:

1. Скопировать или создать проверенную ссылку на полный набор артефактов в `D:\AI`; исходный файл пока сохранить.
2. Сверить SHA-256/размер и завершённость набора шардов.
3. Обновить только один выбранный consumer на canonical path.
4. Выполнить пропорциональный smoke: cold load, корректный model ID, короткий ответ, SSE completion; для agent profile — tool round-trip.
5. Обновить реестр: canonical path, consumer, evidence и статус.
6. Лишь после всех consumers и повторной проверки удалить старую копию или заменить её compatibility-link. Удаление — отдельное, явное действие.

Порядок волн: Sage/QNS → Mirai → Saluki → Strata/QNS packs → Qwen/Bonsai/Gemma и архивные кандидаты → audio и независимые модели.

### 3. Изменение launch-скриптов и llama-swap

1. Убрать из активных скриптов пути `D:\LMStudio\models\...` и project-local `models\...`.
2. Скрипты должны принимать `AI_ROOT`/`MODEL_ROOT` с безопасным default `D:\AI` либо разрешать artifact ID через реестр.
3. `llama-swap` обновлять по явным model IDs; перед reload проверять gateway traffic и `/running`. Стабильный alias `assistant` не является объектом эксперимента.
4. Сначала обновить Sage, QNS, Mirai и Saluki. Исторические benchmark runners мигрировать после активных сервисов и не запускать во время переписывания путей.
5. Нельзя заменять пути массовым search/replace: каждый consumer подтверждается собственным smoke.

### 4. Runtime bundles и документация

1. Runtime bundles и DLL хранить за пределами `benchmark-models`, предпочтительно в `D:\AI\runtimes\<runtime-id>`.
2. Для каждого runtime добавить лёгкий `docs/runtimes/<runtime-id>.md` в benchmark project: upstream source, commit/release, CUDA, команды сборки, совместимые форматы, флаги, известные ограничения и ссылки на evidence.
3. Build trees и исходные форки переносить только отдельной волной после проверки лицензии, `.git` и всех зависимых сборок. Документ не должен обещать, что наличие runtime bundle доказывает рабочий инференс.

### 5. Evidence и отчёты

1. Raw SSE, server logs, telemetry и крупные JSONL хранить в `D:\AI\evidence\<experiment>\<date>`.
2. В `benchmark-models` оставлять Markdown-отчёт, manifest summary и ссылки на evidence.
3. Добавить в индекс локальные Sage и QNS evidence; Mirai external suite маркировать как другой стенд; community Strata results — как external, не local-verified.

## Критерии приёмки

- Каждый weight/draft/mmproj/control-vector/runtime имеет запись в `catalog_models.yaml`.
- Ни один активный launcher не ссылается на старый project-local или `D:\LMStudio\models` путь.
- Sage, QNS, Mirai и Saluki успешно проходят согласованный smoke из `D:\AI`.
- В `benchmark-models` не появляются веса, runtime bundles и большие raw evidence.
- Каждое удаление старой копии подтверждено новым рабочим consumer, SHA/file-ID audit и отсутствием зависимых старых маршрутов.
- Worktree `benchmark-models-c15`, `-c17`, `-c25`, `-c4` и `-integration` рассматриваются отдельно: для каждого требуется решение `merge`, `archive` или `keep`; вручную их не удалять.

## Неизвестные, которые нужно разрешить перед переносом

> Исторический список ниже закрыт для операции переноса: исходные деревья и старые потребители проверены настолько, насколько это возможно без удаления Git/source проектов. Открытые provenance-задачи перечислены в итоговом отчёте.

- Какие из совпадающих по размеру Mirai/Strata/QNS файлов уже являются hardlink/reparse-point.
- Какие standalone launchers и внешние клиенты ещё используют старые пути.
- Какие runtime source trees следует хранить как build source, а какие — только описать и скачивать по инструкции.
- Политика хранения архивных и неиспользуемых моделей после проверки дедупликации.

## Минимальная проверка после каждой волны

1. Hash/file identity нового набора.
2. Проверка пути в consumer.
3. Cold load и короткая корректность.
4. Завершённый SSE.
5. Проверка, что старый активный профиль и его VRAM state не были нарушены.

