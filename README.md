# benchmark-models

Лаборатория тестирования локальных LLM на стенде **srv-test** (RTX 4060 Ti 16GB / 64GB RAM / Windows).
Стартовая точка — Qwen3.6-35B-A3B-TQ3_4S (2026-08-17). Каждая следующая модель тестируется по единой методике.

## Рабочие профили

Активный набор на `srv-test` и роли профилей — [быстрый справочник](docs/MODELS-QUICK-REFERENCE.md) (сверка 2026-11-30): **Mirai S 27B** — одна тяжёлая сессия с реально длинным контекстом; **QNS S-small** — длинная генерация со свежим 250K входом (51.8 tok/s @250K); **Strata IQ2_XS** — активный шлюз повседневных задач; **Unsloth UD-IQ3_XXS** — база для сравнения квантов и драфтеров. Ниже — параметры и последняя полная проверка профиля Mirai S, ранее называвшегося основной рабочей сборкой.

**Профиль Mirai S (тяжёлая сессия)** — сервер на `srv-test`, запускаемый `D:\!Projects\mirai-s-ada\run_mirai_11200.ps1`. Параметры сверены 2026-10-15: Mirai S, порт `11200`, 2 слота по 262144 токена (`-c 524288 -np 2`), `--kv-unified`, `--kv-vram-cells 220000`, KV `q4_0`, `--cache-ram 16384`, MTP n4 + N-gram n4/m32, tail n2, draft-window 8192. Мультимодальный проектор: `models/mmproj-Qwen3.8-27B-base-f16.gguf` с флагом `--no-mmproj-offload` (веса проектора загружаются в системную RAM DDR5, не занимая VRAM). `--cache-ram` относится к серверному prompt cache, а не к лимиту памяти всего хвоста Tiered KV.

**Результат проверки 2026-10-13:** на том же ADA-бинарнике build 10795 / commit 9b28b6057, с весами и параметрами этого профиля, в изолированном запуске на 18110 пройдены 17/17 smoke/retrieval-проверок до250000 токенов в каждом запросе. Два холодных 250k дали последний ответ через 41.6 мин; одновременная генерация двух полностью заполненных слотов ещё не проверена. Короткое качество 12/13 во всех контрольных режимах; преимущество hybrid над чистым MTP n3 по качеству не установлено. Рабочая конфигурация сохранена, сервис 11200 после тестов остановлен. Рекомендация: сохранить сборку как основу для одной тяжёлой сессии, отдельно проверить законченный код и повторное использование кеша и параллельную нагрузку. [Подробные выводы](docs/RESULTS/2026-10-13_mirai-s-audit-and-validation.md#выводы-о-текущей-основной-рабочей-сборке).

## Карта проекта

```text
benchmark-models/
├── AGENTS.md                    — маршрут чтения для Codex
├── CHANGELOG.md                 — изменения стенда, профилей и методики по датам (с 2026-12-12)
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
├── tundra-rnd/                  — R&D-проект по развитию `alesha-pro/Tundra` (`sm_86` + `sm_89`): методология, план, реестр гипотез, патчи, скрипты и компактные evidence
├── experiments/<ID>/            — новые планы, manifests и experiment-specific runners
├── scripts/                     — shared tools и исторические runners (сырые результаты не отслеживаются)
│   ├── evaluate_model.py        — legacy smoke-only runner; не использовать для matched benchmark
│   └── legacy/                  — исторические конфиги запуска
├── archive_legacy/              — замороженные прежние сценарии и методики
├── archive_legacy/benchmark-panel/ — сценарии исторической Linux-панели 2026-07 (итоги — в docs/RESULTS/2026-07-08_llamacpp-16gb-panel.md)
├── downloads/                   — исторические материалы (логи не отслеживаются); новые outputs сюда не писать
├── runtime-*/                   — ignored project-local runtime trees; migration audit pending
└── D:\AI\evidence\benchmark-models\ — raw evidence вне Git (не внутри проекта)
```

## Что читать по задаче

Быстрый обзор моделей: [MODELS-QUICK-REFERENCE.md](docs/MODELS-QUICK-REFERENCE.md) — статус, сила/слабость и применение в одну строку на модель.

OrbitLM 1.8B Thinking: [движки, кванты и предел контекста](docs/RESULTS/2026-11-26_ORBITLM-engines-quants-context.md). vLLM FP8 — 26 624 токена; llama.cpp с квантованным KV — 32K нативно и 44K с yarn; MATH-500 (50 задач): FP8 60.0%, Q8_0 58.0%, Q4_K_M 44.0%.

Flash-Next Unsloth UD-IQ3_XXS: [краткая карточка](docs/RESULTS/2026-11-07_FLASHNEXT31-working-profile.md), [оптимизация](docs/RESULTS/2026-11-07_FLASHNEXT31-unsloth-optimization.md), [покрытие](experiments/FLASHNEXT31/optimization-coverage.md). 51 измеренный запуск отбора, подтверждены 253697 входных токенов и 36/36 ответов за час.

Inkling-2-Mini GSQ-RCO IQ3_S на 16 ГБ: [контекст против скорости](docs/RESULTS/2026-11-29_INKLING2-iq3s-16gb.md). Движок `maya-ik2`, FP8 KV; подтверждено 261 565 токенов с NIAH, практический профиль 131K при 45.6 tok/s. Статус: partial — quality suites не запускались.

Mistral 5 Nano Preview (NemoChonk 95B-A7B, GSQ-RCO): [отчёт](docs/RESULTS/2026-12-20_MISTRAL5NANO-intake.md), [план](experiments/MISTRAL5NANO/plan.md), [manifest](experiments/MISTRAL5NANO/manifest.yaml). Статус: partial. На RTX 4060 Ti (llama.cpp `3e09b63`, `--load-mode none -ub 2048 --n-cpu-moe 30`) decode 25.6–27.5 tok/s на коротком входе; NIAH 3/3 до 128K, на 121 896 токенах prefill падает до 151 tok/s, decode 19.5 tok/s. MTP, vision, tools, общая quality-батарея и 256K не проверялись.

Swift-Qwen4 на RTX 4060 Ti: [Tundra v0.1.0 против Strata, 27 декабря](docs/RESULTS/2026-12-27_SWIFTQWEN4-tundra.md). На трёх задачах с кодом время сократилось на 18,6% с MTP4 и 24,8% с DFlash2. На запросе 247K Tundra дважды прочитала контекст: 168 с против 94 с.

Betelgeuse v0.10.1 на Windows/SM89: [отчёт](docs/RESULTS/2026-12-16_BETELGEUSE-qwen4-windows-sm89.md). Для sm_89 собирается только с локальным патчем (`experiments/SWIFTQWEN4/betelgeuse-sm89.patch`); UD-IQ4_XS, Swift IQ3_XXS и драфт Sagittarius-A DFlash2 загружаются, качество 5/6 на шести задачах. Для этого стенда выигрыша нет: legacy-скорость в 2–4 раза ниже Strata Swift MTP4, максимум контекста 247K при 20 tok/s decode; профиль в llama-swap не добавляли.

Swift-Qwen4-35B-A3B против базы Qwen4-35B-A3B (оба GSQ-RCO IQ3_XXS): [отчёт](docs/RESULTS/2026-12-14_SWIFTQWEN4-swift-first.md). Статус: passed (matched A/B, 2026-12-14). На 247 531 токене Swift даёт prefill 2 791 tok/s и decode 91.2 tok/s за один проход (97 с); база на 110K и 247K делает второй проход (188 с на 247K). Качество 5/6 при low и xhigh. Новая MTP-голова Qwen4 от 7 декабря, DFlash2-маршрут для кода/JSON и контекст 1M — в [CHANGELOG.md](CHANGELOG.md).

Looped-Qwen3.8-Flash-Next (адаптер 268 МБ поверх GSQ-RCO IQ2_XS): [отчёт](docs/RESULTS/2026-12-09_LOOPEDQWEN4EXP-smoke.md), [план](experiments/LOOPEDQWEN4EXP/plan.md). Статус: passed (smoke, 2026-12-09). Движок форка `alesha-pro/Strata` (`feat/looped-qwen4exp`) собран под CUDA 12.8/sm_89; smoke без адаптера и с `--loop-passes 2` прошёл, движок подтвердил контекст 262144. Скорость и качество этим шагом не измерялись.

Qwen4 UD-IQ4_XS на RTX 4060 Ti: [отчёт](docs/RESULTS/2026-12-05_QWEN4IQ4-intake.md), [план](experiments/QWEN4IQ4/plan.md). Статус: основной этап измерен (2026-12-06), проверка неполная. Профиль IQ4 Strata MTP2 в один слот — текущий практический кандидат: 250 171 токен вместе с изображением извлечён верно, 73.3–75.8 tok/s на 250K. Один повтор 250K с другим префиксом модель отказалась выполнять; устойчивость, конкурентность и полная quality-батарея не завершены.

Qwen3.6-28B-REAP20-A3B Q3_K_M (C4): [отчёт](docs/RESULTS/2026-09-30_c4-reap20-q3km.md). Выполнен 2026-09-30, в `main` возвращён 2026-12-26 из невлитой ветки. Retrieval 5/5 на 128 717–251 811 реальных токенах (decode 37.2→24.9 tok/s, VRAM 15 144 MiB). RU/agent smoke 4/5: модель неверно назвала автора «Мастера и Маргариты», поэтому отсутствие деградации русского не подтверждено.

Sage APEX-I MiniPlus: [C26 intake](experiments/C26/manifest.yaml), [принятый upstream-план](docs/TASKS-SAGE-A1.5-APEX-MINIPLUS.md). Измерено на текущей RTX 4060 Ti / 64 ГБ: [150K/192K](docs/RESULTS/2026-10-28_c26-sage-long-context.md) — decode 35.3/32.1 t/s; [256K](docs/RESULTS/2026-10-28_c26-sage-256k-stability.md) — 20.8-часовая нагрузка 6/6, retrieval exact, TG 24.7–25.5 t/s. Полная quality/agent battery открыта.

Swift 1.5 Flash-Next: [SWIFT15 plan](experiments/SWIFT15/plan.md), [manifest](experiments/SWIFT15/manifest.yaml). Статус: оба шарда скачаны и прошли SHA-256 (`download_verified_waiting_for_gpu`); inference пока не запускался. Первая попытка pipeline 2026-10-26 остановилась на загрузке — [запись](docs/RESULTS/2026-10-26_SWIFT15-initial.md).

GigaChat 4 37B-A4B (Q4_K_M, RustingStrata v1.8.0): [план](experiments/GIGACHAT4/plan.md), [manifest](experiments/GIGACHAT4/manifest.yaml), [отчёт](docs/RESULTS/2026-12-09_GIGACHAT4-engine-context.md). Статус: partial. Первичные замеры 2026-12-09 на RTX 4060 Ti: decode 32–37 tok/s до 18K и 23–29 tok/s на 32K, cold prefill 350–470 tok/s от 2K до 32K, VRAM до 15.5 ГиБ; прогноз обвала prefill из-за CPU-индекера до 32K не подтвердился. Не измерены llama.cpp-контроль, MTP, quality suite и reasoning-режим.

Flash-Next QNS (Strata, S/S-small): [сравнение четырёх профилей на 250K](docs/RESULTS/2026-11-07_FLASHNEXT31-strata-250k.md), [референсные профили 128K/256K и сравнение с Mirai](docs/RESULTS/2026-10-20_flash-next-qns-reference.md). Локально измерены: S-small — 52.5 tok/s @64K и 51.8 @250K (рабочий выбор для длинной генерации), S — 45.5 @250K; часовая нагрузка 34/34.

Strata sampling, seed и сравнение стеков: [кандидат для разбора](docs/TASKS-STRATA-SEED-CANDIDATE.md); эксперимент не запускался.

Изменения стенда, профилей и методики по датам — [CHANGELOG.md](CHANGELOG.md) (ведётся с 2026-12-12).

| Задача | Маршрут |
|---|---|
| R&D и PR для движка `alesha-pro/Tundra` | [Обзор](tundra-rnd/README.md) → [методология](tundra-rnd/METHODOLOGY.md) → [реестр гипотез](tundra-rnd/EXPERIMENTS.md) → [стандарты PR](tundra-rnd/STANDARDS.md) → [план](tundra-rnd/PLAN.md) |
| GigaChat4 quant quality Q3+ | [план](experiments/GIGACHAT4/plan.md) → [manifest](experiments/GIGACHAT4/manifest.yaml) → [quality runner](experiments/GIGACHAT4/quality_suite.py) + [paired comparator](experiments/GIGACHAT4/compare_quality.py) |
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
| Развернуть и тюнить лучший Qwen4-профиль на 4× V100 + 512 ГБ RAM | [Инструкция V1004X](docs/V1004X-DEPLOY.md) — alesha-main + DFlash2 + shadow, сборка sm_70/CUDA 12, находки help/harm, гипотезы и ворота |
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

Публичный репозиторий — `Realmagnum/benchmark-models`. История и файлы прошли маскирование: авторы `Realmagnum <realmagnum@gmail.com>`, внутренние домены, логины и адреса узлов заменены нейтральными значениями (`*.example.invalid`, `realmagnum`); хост `srv-test` и канонические пути `D:\AI` сохранены намеренно. Полные правила и процедура — в [AGENTS.md](AGENTS.md#маскирование-данных-перед-публикацией). Перед публикацией новых правок сверяйтесь с ними и не добавляйте токены или локальные ключи в Git. Публикация — одной командой `python scripts/publish.py` и только по явной просьбе; правила веток и публикации — в [AGENTS.md](AGENTS.md#ветки-и-публикация).

## Что остаётся локально

В репозиторий попадают только исходники, конфигурация и отчёты. Веса моделей,
кэши, сборки рантаймов, датасеты и архивы остаются на машине: правила перечислены
в `.gitignore`.

Пользовательский текст `corpus/books/Лабиринт отражений.txt` не отслеживается с 2026-12-26:
он нужен историческим runner'ам (C4, C15, C16) и лежит только на стенде.

Исторические сырые логи и результаты (`scripts/*.log|json|jsonl`, `downloads/*.log`) с 2026-12-26
тоже не отслеживаются. Их канонические копии лежат в `D:\AI\evidence\benchmark-models\legacy-tracked\`,
а на стенде файлы оставлены на прежних местах: исторические runner'ы пишут и читают их там же,
и ссылки в датированных отчётах на стенде работают.

Два Git-hook'а лежат в `.githooks/`. `pre-commit` отклоняет любой добавляемый файл больше
25 MiB — даже если его попытались добавить принудительно. `pre-push` не даёт отправить на
публичное зеркало ничего, кроме замаскированной ветки `main`. После нового клона их ставит одна
команда: она пишет лаунчеры в служебный каталог Git, поэтому хуки работают на любой извлечённой
ветке и берут проверяющий скрипт из `main`.

```sh
python scripts/install_hooks.py
```

Защита публикации проверяется сквозным тестом: во временном клоне он пробует отправить в
поддельное зеркало то, что должно быть отклонено, и публикует через `publish.py`; настоящие
remote не используются.

```sh
bash scripts/tests/test_publish_guard.sh
```

Состояние рабочей копии показывает одна команда — в начале работы `--pre`, перед завершением `--post`:

```sh
python scripts/repo_check.py --pre
```

Для свежего клона те же проверки запускает `.gitea/workflows/ci.yml` на Gitea (нужен
зарегистрированный runner): unit-тесты `scripts/tests` и `python scripts/repo_check.py --ci` —
ссылки, размер файлов, сырые артефакты, YAML и пригодность всего дерева к публикации.
