# Tundra R&D (`tundra-rnd`) — Ampere (`sm_86`) & Ada (`sm_89`) Engineering Workspace

Основной рабочий каталог проекта по развитию и доработке инференс-движка [alesha-pro/Tundra](https://github.com/alesha-pro/Tundra) внутри репозитория `benchmark-models`. Фокус — практическая польза **одновременно для Ampere (`sm_86`) и Ada Lovelace (`sm_89`, 8–32 ГБ VRAM)** в строгом соответствии с курсом мейнтейнера и [CONTRIBUTING.md](https://github.com/alesha-pro/Tundra/blob/main/CONTRIBUTING.md).

## Структура каталога

- [METHODOLOGY.md](METHODOLOGY.md) — полная методология проекта: 3 эшелона бэклога, 4-ступенчатая воронка Kill-fast, фиксация артефактов, выводов и отрицательных результатов.
- [STANDARDS.md](STANDARDS.md) — операционный чеклист перед каждым PR (гейты, `SpillGate`, изоляция `sm_86`, cleanroom).
- [EXPERIMENTS.md](EXPERIMENTS.md) — журнал результатов; [campaign.json](campaign.json) — очередь Ada AutoResearch, EXP-008…040. Запуск и возобновление — в [плане](PLAN.md).
- [PLAN.md](PLAN.md) — пошаговый план работ по фазам.
- [RESEARCH.md](RESEARCH.md) — исследовательский разбор: эволюция Tundra (`v0.1.0` → `v0.2.2` → `bfecf603e`), ревью автора, синергия `sm_86` + `sm_89`, таблицы A-B-B-A и анализ пересечений.
- [AGENTS.md](AGENTS.md) — инструкции для агентов в каталоге `tundra-rnd` (дополняют корневой [../AGENTS.md](../AGENTS.md)).
- `patches/` — патчи 01–06 на базе `0ffceb1fd`; [07](patches/07-wide-lora-scope.patch) — исправление области видимости `check_rt_lora` для `2c2b251d6`.
  [08](patches/08-iq4-xs-il-parity.patch) отклонён, [09](patches/09-iq4-xs-ada-multi.patch) прошёл паритет Ada, но заблокирован SpillGate; [10](patches/10-windows-ci-portability.patch) исправляет два теста Windows.
  [11](patches/11-pr54-ada-t1.patch) — дополнение к 02 для T=1 на AD106/AD107 с проверкой ключа 890. Применять после 02.
  [12](patches/12-terminal-readme-docs.patch) и [13](patches/13-docker-context-docs.patch) — независимые исправления README архива и Docker после #93.
  [14](patches/14-bench-model-quant.patch) исправляет квантование в отчёте `bench run` (#36); [15](patches/15-bench-frozen-bundle.patch) сверяет корпус с опубликованным SHA-256 после удаления страницы протокола (#95).
- `pr-bodies/` — тексты описаний PR и ответов ревьюеру (`--body-file`, UTF-8).
- `scripts/` — инструменты сборки, профилирования и воспроизводимой валидации на `srv-test`:
  - `scripts/build_tundra.ps1` — изолированная сборка Windows (VS 2022 MSVC 19.44 + CUDA 12.8.93 + Ninja, вынос `TEMP`/`TMP` на `F:\tundra-work\`).
  - [campaign.py](scripts/campaign.py) — запуск очереди и сверка upstream; [gates.py](scripts/gates.py) — аудит и проверки активации.
  - [upstream.py](scripts/upstream.py) — сравнение закреплённой базы с main без переключения ветки; [dispatch.py](scripts/dispatch.py) — CPU-проверка выбора строк #54.
  - [radar.py](scripts/radar.py) — сверка каждые 6 часов; [integration.py](scripts/integration.py) — изолированный контроль релиза; [regression.py](scripts/regression.py) — поиск первого проблемного коммита. [Расписание и возобновление](PLAN.md).
  - [parity.py](scripts/parity.py) — IQ4_XS, отчёты Ampere, сравнение таблиц AD106 с main и #54.
  - [ab_tundra.py](scripts/ab_tundra.py) — `tundra-abba-v3`: время до корректного ответа, `median ± MAD`, телеметрия `nvidia-smi`, холодная загрузка, прогрев и измерения.
  - `scripts/nsys_triage.ps1` — быстрый `nsys`-триаж топ-ядер GPU перед правками `.cu`.
  - `scripts/canary_quality.py` — лёгкая Tier-3 проверка качества (deterministic smoke parity + loop detector + 5-needle 128K recall).
  - [frost_audit.py](scripts/frost_audit.py) — [ревизии FROST и проверка STRP](evidence/exp014-frost-20270101.json), абсолютных смещений GGUF и индекса.
- `evidence/` — компактные JSON-сводки прогонов на RTX 4060 Ti 16 GB (сырые логи и дампы хранятся вне Git на `F:\tundra-work\` / `D:\AI\evidence\benchmark-models\tundra-rnd\`).

## Статус наших PR в `alesha-pro/Tundra` (срез 2027-01-01)

| PR | Ветка | Эшелон | Статус | Рекомендуемое действие |
|---|---|---|---|---|
| `#5` | — | Tier 2 | **MERGED** (`972e020ee`) | Принят в `v0.2.2`: `--lookup-max-t 12` на wide CUDA builds (`STRATA_WINDOW_MAX_T >= 12`). |
| `#8` | `pr/ada-sm89-preset-and-mmvq` | Tier 2 | **MERGED** (`96d54b65e`) | Только пресет `ada-89`. Ошибка широкой сборки отслеживается отдельно. |
| `#7` | `pr/ada-sm89-rtx30-exact` (`91340f7eb`) | Tier 1 | **CHANGES REQUESTED** | [Ревью](https://github.com/alesha-pro/Tundra/pull/7#pullrequestreview-6583528758): сохранить #55, устранить зависимость CUDA от изменения host policy, повторить SpillGate (350 блокировок у автора). |
| `#55` | `pr/ada-sm89-cpu-iq-exact1` | Tier 2 | **MERGED** (`7e52affce`) | [На старом pin sequence +4.36%](evidence/exp012-fixed-20270101.json). Для сравнения после слияния нужны явные `0 → 1`. |
| `#6` | `pr/ada-sm89-defaults` (`9bdbeb7c4`) | Tier 3 | **Draft** | [Повтор 128K](evidence/exp011-fixed-20270101.json): 8/8 строгих JSON, 5/5 фактов каждый раз. Отключение W8A8 замедлило ответ на 7.09%. |
| `#93` | `8d1f932d5` | Tier 1 | **MERGED** (`0ca93b442`) | Удалены два пути из payload. [Два локальных продолжения #95](pr-bodies/packaging_95.md). |
| `#54` | `pr/ada-sm89-mmvq-l2-ad106` (`0af4c49c5`) | Tier 3 | **Draft** | [T=1 Q3_K](evidence/exp024-fix-20270101.json) исправлен локально в 11. Нужны CUDA, `SpillGate` на `sm_86` и [трасса реального выбора MMVQ](evidence/exp024-shapes-20270101.json) перед ABBA. |
| `#56` | `pr/ada-sm89-adapt-fetch-16g` (`c3b4c2697`) | Tier 3 | **CLOSED** | EXP-007 INVALID: движок отключил fetch. Для проверки нужен file tier. |

02.01.2027 по #95 переведены в **Ready for review** три PR от `d32af75c8`: [#107 Docker](https://github.com/alesha-pro/Tundra/pull/107) (`28c9c2934`), [#108 README](https://github.com/alesha-pro/Tundra/pull/108) (`b08b9a075`), [#109 benchmark](https://github.com/alesha-pro/Tundra/pull/109) (`e1af6d26f`). Все три ошибки воспроизведены на базе. [Журнал проверок](EXPERIMENTS.md) включает результаты на Windows, Linux и после пробного слияния с `c30b4d86b`.

Позднее 01.01 GitHub SpillGate прошёл на всех трёх PR. [Новый main](evidence/radar-c30b4d86b.json) `c30b4d86b` отличается от v0.3.2 (`0cfedaecf`) каналами обновления и CI; `engine/` совпадает. В `03983ee11` upstream включил точный diff 07. Для этого дерева интеграция собирает чистый исходник; на старом pin остаётся 07. При изменении blob `shared_expert.cu` автоматическое исключение 07 требует нового ревью. `6d1634513` уже учитывает Engram и приоритет основного файла в benchmark, поэтому контрпример к #102 нельзя переносить на текущий main без перепроверки.

[Сводка для автора: Swift на физической 4060 Ti](pr-bodies/ada_fixed_20270101.md) · [Сверка main](evidence/radar-d32af75c8.json) · [Аудит FROST](RESEARCH.md#frost-01012027).

## Среда тестирования (`srv-test`)

- **GPU:** NVIDIA GeForce RTX 4060 Ti 16 GB (`sm_89`, AD106, 34 SMs, 32 MiB L2), драйвер `610.88`.
- **ОС / тулчейн:** Windows 11, VS 2022 Community (MSVC `19.44.35226.0`), CUDA `12.8.93`, Ninja, Python 3.12.
- **Базовый стенд:** `D:\!Projects\Tundra`, рабочие артефакты `F:\tundra-work\`, тестовые нагрузки `D:\!Projects\benchmark-models\experiments\SWIFTQWEN4\`.
