# Tundra R&D (`tundra-rnd`) — Ampere (`sm_86`) & Ada (`sm_89`) Engineering Workspace

Основной рабочий каталог проекта по развитию и доработке инференс-движка [alesha-pro/Tundra](https://github.com/alesha-pro/Tundra) внутри репозитория `benchmark-models`. Фокус — практическая польза **одновременно для Ampere (`sm_86`) и Ada Lovelace (`sm_89`, 8–32 ГБ VRAM)** в строгом соответствии с курсом мейнтейнера и [CONTRIBUTING.md](https://github.com/alesha-pro/Tundra/blob/main/CONTRIBUTING.md).

## Структура каталога

- [METHODOLOGY.md](METHODOLOGY.md) — полная методология проекта: 3 эшелона бэклога, 4-ступенчатая воронка Kill-fast, фиксация артефактов, выводов и отрицательных результатов.
- [STANDARDS.md](STANDARDS.md) — операционный чеклист перед каждым PR (гейты, `SpillGate`, `tundra-abba-v2`, изоляция `sm_86`, cleanroom).
- [EXPERIMENTS.md](EXPERIMENTS.md) — реестр всех гипотез и замеров (`EXP-001`..`EXP-007`) с вердиктами `MERGED` / `PR Ready` / `Draft` / `Kill`.
- [PLAN.md](PLAN.md) — пошаговый план работ по фазам.
- [RESEARCH.md](RESEARCH.md) — исследовательский разбор: эволюция Tundra (`v0.1.0` → `v0.2.2` → `bfecf603e`), ревью автора, синергия `sm_86` + `sm_89`, таблицы A-B-B-A и анализ пересечений.
- [AGENTS.md](AGENTS.md) — инструкции для агентов в каталоге `tundra-rnd` (дополняют корневой [../AGENTS.md](../AGENTS.md)).
- `patches/` — экспортированные `.patch`-файлы актуальных веток на базе `0ffceb1fd`.
- `pr-bodies/` — тексты описаний PR и ответов ревьюеру (`--body-file`, UTF-8).
- `scripts/` — инструменты сборки, профилирования и воспроизводимой валидации на `srv-test`:
  - `scripts/build_tundra.ps1` — изолированная сборка Windows (VS 2022 MSVC 19.44 + CUDA 12.8.93 + Ninja, вынос `TEMP`/`TMP` на `F:\tundra-work\`).
  - `scripts/ab_tundra.py` — чистый A-B-B-A раннер (`tundra-abba-v2`) с `median ± MAD`, порогом значимости (`>= 2%` и `>= 2×MAD`), телеметрией `nvidia-smi` (`clocks`/`temp`/`power`) и опциональным `--lock-clocks`.
  - `scripts/nsys_triage.ps1` — быстрый `nsys`-триаж топ-ядер GPU перед правками `.cu`.
  - `scripts/canary_quality.py` — лёгкая Tier-3 проверка качества (deterministic smoke parity + loop detector + 5-needle 128K recall).
- `evidence/` — компактные JSON-сводки прогонов на RTX 4060 Ti 16 GB (сырые логи и дампы хранятся вне Git на `F:\tundra-work\` / `D:\AI\evidence\benchmark-models\tundra-rnd\`).

## Текущий статус наших PR в `alesha-pro/Tundra` (на 2026-12-30)

| PR | Ветка | Эшелон | Статус | Рекомендуемое действие |
|---|---|---|---|---|
| `#5` | — | Tier 2 | **MERGED** (`972e020ee`) | Принят в `v0.2.2`: `--lookup-max-t 12` на wide CUDA builds (`STRATA_WINDOW_MAX_T >= 12`). |
| `#8` | `pr/ada-sm89-preset-and-mmvq` (`2a0a86876`) | Tier 2 | **Ready** | Оставить Ready; согласовать пресет `ada-89` с `#53` (`dexloom`). |
| `#7` | `pr/ada-sm89-rtx30-exact` (`8012dc756`) | Tier 1 | **Ready** | Оставить Ready; `SpillGate` на `sm_86` зелёный (0 новых spill'ов). |
| `#55` | `pr/ada-sm89-cpu-iq-exact1` (`b927b2e37`) | Tier 2 | **Ready** | Оставить Ready; побитово-точный `+1.9..4.2%` TG под спиллом. |
| `#6` | `pr/ada-sm89-defaults` (`f2928e3a6`) | Tier 3 | **Ready → Draft** | Перевести в Draft до прогона `canary_quality.py` (5-needle 128K на Ada). |
| `#54` | `pr/ada-sm89-mmvq-l2-ad106` (`63f88e215`) | Tier 3 | **Draft** | Держать Draft до отдельного PR-фикса `IlIQ4XS` и A-B-B-A на K-quant (`UD-Q4_K_XL`) + `SpillGate` на `sm_86`. |
| `#56` | `pr/ada-sm89-adapt-fetch-16g` (`c3b4c2697`) | Tier 3 | **Draft → Close (Kill)** | Закрыть с фиксацией отрицательного результата (`-1.92%` TG на `diff-edit` и `finish_reason=length` на `json-write`). |

## Среда тестирования (`srv-test`)

- **GPU:** NVIDIA GeForce RTX 4060 Ti 16 GB (`sm_89`, AD106, 34 SMs, 32 MiB L2), драйвер `610.88`.
- **ОС / тулчейн:** Windows 11, VS 2022 Community (MSVC `19.44.35226.0`), CUDA `12.8.93`, Ninja, Python 3.12.
- **Базовый стенд:** `D:\!Projects\Tundra`, рабочие артефакты `F:\tundra-work\`, тестовые нагрузки `D:\!Projects\benchmark-models\experiments\SWIFTQWEN4\`.
