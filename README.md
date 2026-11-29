# benchmark-models

Лаборатория тестирования локальных LLM на стенде **srv-test** (RTX 4060 Ti 16GB / 64GB RAM / Windows).
Стартовая точка — Qwen3.6-35B-A3B-TQ3_4S (2026-08-17). Каждая следующая модель тестируется по единой методике.

## Текущая основная рабочая сборка Mirai S

**Выбранная конфигурация для повседневной работы** — профиль сервера на `srv-test`, запускаемый `D:\!Projects\mirai-s-ada\run_mirai_11200.ps1`. Параметры сверены 2026-10-15: Mirai S, порт `11200`, 2 слота по 262144 токена (`-c 524288 -np 2`), `--kv-unified`, `--kv-vram-cells 220000`, KV `q4_0`, `--cache-ram 16384`, MTP n4 + N-gram n4/m32, tail n2, draft-window 8192. Мультимодальный проектор: `models/mmproj-Qwen3.8-27B-base-f16.gguf` с флагом `--no-mmproj-offload` (веса проектора загружаются в системную RAM DDR5, не занимая VRAM). `--cache-ram` относится к серверному prompt cache, а не к лимиту памяти всего хвоста Tiered KV.

**Результат проверки 2026-10-13:** на том же ADA-бинарнике build 10795 / commit 9b28b6057, с весами и параметрами этого профиля, в изолированном запуске на 18110 пройдены 17/17 smoke/retrieval-проверок до250000 токенов в каждом запросе. Два холодных 250k дали последний ответ через 41.6 мин; одновременная генерация двух полностью заполненных слотов ещё не проверена. Короткое качество 12/13 во всех контрольных режимах; преимущество hybrid над чистым MTP n3 по качеству не установлено. Рабочая конфигурация сохранена, сервис 11200 после тестов остановлен. Рекомендация: сохранить сборку как основу для одной тяжёлой сессии, отдельно проверить законченный код и повторное использование кеша и параллельную нагрузку. [Подробные выводы](docs/RESULTS/2026-10-13_mirai-s-audit-and-validation.md#выводы-о-текущей-основной-рабочей-сборке).

## Карта проекта

```text
benchmark-models/
├── AGENTS.md                    — маршрут чтения для Codex
├── docs/
│   ├── METHODOLOGY.md           — процедура оценки и границы старой батареи
│   ├── SRVTEST_GUIDE.md          — регламент замеров на стенде
│   ├── EXPERIMENT_WORKFLOW.md    — единый процесс новых экспериментов и хранения evidence
│   ├── RIG.md                    — стенд, совместимость форков, известные ловушки
│   ├── FINDINGS.md               — выводы с условиями применимости
│   ├── TASKS.md                  — очередь A–E и исключения из общих ограничений
│   ├── MODELS-QUICK-REFERENCE.md — быстрый справочник по моделям (что есть, что проверено, что снято)
│   ├── TASKS-*.md                — подробные планы отдельных сравнений
│   ├── DFLASH2.md                — подготовка и ограничения DFlash2
│   ├── RESULTS/README.md         — тематический индекс всех отчётов
│   ├── SUMMARY.md               — исторический снимок на 2026-09-08
│   ├── LOG-autonomous.md         — исторический журнал, читать адресно
│   └── document_writing.md       — правила обновления документации
├── templates/model-report.md    — шаблон отчёта
├── experiments/<ID>/            — новые планы, manifests и experiment-specific runners
├── scripts/                     — shared tools и исторические runners/артефакты
│   ├── evaluate_model.py        — legacy smoke-only runner; не использовать для matched benchmark
│   └── legacy/                  — исторические конфиги запуска
├── archive_legacy/              — замороженные прежние сценарии и методики
├── archive_legacy/benchmark-panel/ — сценарии исторической Linux-панели 2026-07 (итоги — в docs/RESULTS/2026-07-08_llamacpp-16gb-panel.md)
├── downloads/                   — исторические материалы; новые outputs сюда не писать
├── runtime-*/                   — ignored project-local runtime trees; migration audit pending
└── D:\AI\evidence\benchmark-models\ — raw evidence вне Git (не внутри проекта)
```

## Что читать по задаче

Быстрый обзор моделей: [MODELS-QUICK-REFERENCE.md](docs/MODELS-QUICK-REFERENCE.md) — статус, сила/слабость и применение в одну строку на модель.

Flash-Next Unsloth UD-IQ3_XXS: [краткая карточка](docs/RESULTS/2026-11-07_FLASHNEXT31-working-profile.md), [оптимизация](docs/RESULTS/2026-11-07_FLASHNEXT31-unsloth-optimization.md), [покрытие](experiments/FLASHNEXT31/optimization-coverage.md). 51 измеренный запуск отбора, подтверждены 253697 входных токенов и 36/36 ответов за час.

Sage APEX-I MiniPlus: [C26 intake](experiments/C26/manifest.yaml), [принятый upstream-план](docs/TASKS-SAGE-A1.5-APEX-MINIPLUS.md). Выполняется на текущей RTX 4060 Ti / 64 ГБ; прогнозы для будущего стенда отделены от измерений.

Swift 1.5 Flash-Next: [SWIFT15 plan](experiments/SWIFT15/plan.md), [manifest](experiments/SWIFT15/manifest.yaml). Статус: оба шарда скачаны и прошли SHA-256; inference пока не запускался. Интеграция и бенч отложены до завершения текущей GPU-нагрузки Sage A1.5 256K.

Flash-Next QNS (Strata, S/S-small): [референсные профили 128K/256K и сравнение с Mirai](docs/RESULTS/2026-10-20_flash-next-qns-reference.md). Статус: исследование и подготовка, без локального запуска QNS.

Strata sampling, seed и сравнение стеков: [кандидат для разбора](docs/TASKS-STRATA-SEED-CANDIDATE.md); эксперимент не запускался.

| Задача | Маршрут |
|---|---|
| Оценить новую модель | [Методика](docs/METHODOLOGY.md) → [регламент](docs/SRVTEST_GUIDE.md) → [стенд](docs/RIG.md) → [runner](scripts/evaluate_model.py) |
| Начать новый эксперимент | [Единый workflow](docs/EXPERIMENT_WORKFLOW.md) → manifest [шаблон](templates/experiment-manifest.yaml) → очередь [TASKS](docs/TASKS.md) |
| Выбрать KV, fit или спекуляцию | [Выводы](docs/FINDINGS.md) → [индекс отчётов](docs/RESULTS/README.md) → скрипт и raw evidence соответствующего эксперимента |
| Найти следующую проверку | [Очередь](docs/TASKS.md) → конкретный план; планы не означают выполненные измерения |
| Mirai MTP против Qwen DFlash, C19 | [План C19](docs/TASKS-MIRAI-MTP-QWEN-DFLASH-AB.md) |
| Mirai против Bonsai | [План сравнения](docs/TASKS-MIRAI-BONSAI-AB.md) |
| Mirai: Prompt Lookup и MTP | [План Lookup](docs/TASKS-MIRAI-LOOKUP-AB.md) → раздел Mirai в индексе отчётов |
| Mirai: двухслотовый профиль и новые треки скорости | [Описание профиля C24](docs/RESULTS/2026-10-12_c24-mirai-s-2slots-256k-unified.md) → [исследовательские треки C24](docs/TASKS-MIRAI-SPEED-60TPS-TRACKS.md); это разные документы с одним ID |
| Mirai: аудит всех наработок и текущая проверка | [Протокол 2026-10-13](docs/TASKS-MIRAI-VALIDATION-2026-10-13.md) → [аудит и результаты](docs/RESULTS/2026-10-13_mirai-s-audit-and-validation.md) |
| Каноническое хранение моделей/runtime/evidence | `D:\AI`; точные model/runtime IDs и пути — [реестр](catalog_models.yaml), runtime recipes — [README](docs/runtimes/README.md) |
| Сравнить обновления используемых рантаймов | [Runtime watch](docs/runtimes/watch/README.md) → реестр источников и профилей → последний обзор и находки |
| HyperQwen и DFlash2 | [План HyperQwen](docs/TASKS-HYPERQWEN-4060TI.md), [DFlash2](docs/DFLASH2.md) → отчёт C18 в индексе |
| Восстановить историю | [Снимок сентября](docs/SUMMARY.md), [журнал](docs/LOG-autonomous.md), датированные отчёты |

Для обзора достаточно этой карты и тематического индекса. Журнал и все отчёты целиком на каждый вопрос читать не требуется. Перед обновлением документов — [правила документации](docs/document_writing.md).

## Как добавить новую модель

1. Проверить модель и draft в `D:\AI\models` по `catalog_models.yaml` до скачивания; сверить размер, происхождение, revision и SHA-256. Большие weights не скачивать в рабочую копию.
2. Создать один experiment ID и план/manifest по [workflow](docs/EXPERIMENT_WORKFLOW.md); уточнить gates и ограничения в `docs/TASKS.md`, compatibility — в `docs/RIG.md` и runtime notes.
3. Проверить exact runtime executable/version и сначала выполнить compatibility smoke. `scripts/evaluate_model.py` — старый smoke-only runner; его `llama-bench` флаги не соответствуют server run, поэтому численные сравнения через него не публиковать.
4. Сравнивать один фактор за раз, matched baseline/candidate и отдельные short/long decode, prefill, correctness и фактическую контекстную глубину. Не запускать параллельно тяжёлые GPU-модели; active profile сохранять/возвращать.
5. Сохранять подробные логи/telemetry в `D:\AI\evidence\benchmark-models\<ID>\<run-id>`; в отчёте оставить компактные таблицы и прямую ссылку на evidence.
6. Заполнить [отчёт](templates/model-report.md) и manifest; обновить статус `TASKS`, одну ссылку в `RESULTS/README.md`, а обобщаемый вывод — `FINDINGS.md`.

Прежняя батарея находится в `archive_legacy/`. Её примеры сохранены в методике как исторические; возвращать скрипты в `scripts/` для следования старому README не требуется.

## Исторические конфиги (снимок на 2026-08-20)

| Модель | Рантайм | Конфиг | TG (короткий) | TG (123k) |
|---|---|---|---|---|
| **Qwen3.6-35B-A3B-MTP UD-Q2_K_XL** ⭐ | mainline (CUDA 12.8) | `-c 131072 -ctk q4_0 -ctv q4_0 -fa on --spec-type draft-mtp --spec-draft-n-max 3 --alias local` | **115 t/s** | **74.0 t/s** |
| Qwen3.6-35B-A3B-MTP-TQ3_4S (резерв) | turbo-tan форк (CUDA 12.8) | `-c 131072 -ctk q8_0 -ctv q8_0 -fa on --spec-type draft-mtp --spec-draft-n-max 2 --alias local` | 109 t/s | 52.7 t/s |

Эндпоинт в этих исторических замерах: `http://127.0.0.1:8095/v1`, alias `local`. Обоснование смены стека: A1–A5 (документация `docs/RESULTS/`).

## Публикация и маскирование

Публичный репозиторий — `Realmagnum/benchmark-models`. История и файлы прошли маскирование: авторы `Realmagnum <realmagnum@gmail.com>`, внутренние домены, логины и адреса узлов заменены нейтральными значениями (`*.example.invalid`, `realmagnum`); хост `srv-test` и канонические пути `D:\AI` сохранены намеренно. Полные правила и процедура — в [AGENTS.md](AGENTS.md#маскирование-данных-перед-публикацией). Перед публикацией новых правок сверяйтесь с ними и не добавляйте токены или локальные ключи в Git.

## Что остаётся локально

В репозиторий попадают только исходники, конфигурация и отчёты. Веса моделей,
кэши, сборки рантаймов, датасеты и архивы остаются на машине: правила перечислены
в `.gitignore`.

Дополнительно локальный Git-hook отклоняет любой добавляемый файл больше 25 MiB —
даже если его попытались добавить принудительно. Для активации после нового клона:

```sh
git config core.hooksPath .githooks
```

- [C26: Sage MiniPlus, проверка 150K/192K](docs/RESULTS/2026-10-28_c26-sage-long-context.md).

- [C26: Sage MiniPlus 256K — ёмкость и длительная нагрузка](docs/RESULTS/2026-10-28_c26-sage-256k-stability.md).
