# AGENTS.md — Tundra R&D (`benchmark-models/tundra-rnd`)

Инструкции для агентов в рабочем каталоге `tundra-rnd` (основная директория проекта R&D по `alesha-pro/Tundra` внутри репозитория `benchmark-models`). Дополняют и не противоречат корневому [../AGENTS.md](../AGENTS.md).

## 1. Контекст и ключевые файлы

Перед началом любой задачи сверься с актуальным состоянием проекта:
- [README.md](README.md) — текущий статус PR и сводка стенда.
- [METHODOLOGY.md](METHODOLOGY.md) — методология проекта (3 эшелона бэклога, воронка Kill-fast, фиксация артефактов и выводов).
- [EXPERIMENTS.md](EXPERIMENTS.md) — реестр всех гипотез (включая `Kill` и `Draft`).
- [STANDARDS.md](STANDARDS.md) — обязательный чеклист перед каждым PR.
- [PLAN.md](PLAN.md) — фазы и приоритеты работ.
- [RESEARCH.md](RESEARCH.md) — эволюция `alesha-pro/Tundra`, ревью автора, таблицы замеров.

## 2. Топология окружения

- **Канонический рабочий каталог (Git, `benchmark-models`):** `D:\!Projects\benchmark-models\tundra-rnd`
- **Локальный форк с аутентификацией GitHub (`gh`, `Realmagnum/Tundra`):** `D:\Tundra-fork` (`origin` = `Realmagnum/Tundra`, `upstream` = `alesha-pro/Tundra`)
- **Тестовый GPU-стенд (`ssh srv-test`):**
  - GPU: NVIDIA GeForce RTX 4060 Ti 16 GB (`sm_89`, AD106, 34 SMs, 32 MiB L2), драйвер `610.88`, Windows 11.
  - Тулчейн: VS 2022 Community (MSVC `19.44.35226.0`), CUDA `12.8.93` (всегда пиновать `nvcc` на `v12.8`, не брать `v13.x`), Ninja, Python 3.12.
  - Репозиторий движка на `srv-test`: `D:\!Projects\Tundra`.
  - Интеграционные сборки и их `TEMP`/`TMP`: `C:\tundra-work\` (разрешено 01.01.2027), резерв — `F:\tundra-work\`. Проверять место на диске сборки (Ada 12 ГиБ, Ampere 24 ГиБ). Бинарники, `.nsys-rep` и сырые логи — вне Git на `F:\tundra-work\` или `D:\AI\evidence\benchmark-models\tundra-rnd\`. Удалять `build-*` только после проверки архива и SHA-256 в `F:\tundra-work\bin\`.
  - Нагрузки `Swift-Qwen4-35B-A3B`: `D:\!Projects\benchmark-models\experiments\SWIFTQWEN4\`.

## 3. Обязательные инженерные правила

1. **Ampere-first (`sm_86`) + польза для `sm_86` и `sm_89`:**
   - Никогда не ломать и не менять поведение `sm_86` без явной задачи и доказательства.
   - При правке `.cu`/`.cuh`/общих заголовков собирать `sm_86` (`ampere-first`) и проверять `SpillGate` / `ModularSpillGate` (**0 новых регистровых spill'ов** относительно `upstream/main`).
   - Перед оптимизацией `.cu`-ядер делать `scripts/nsys_triage.ps1`: не трогать ядра с долей `< 2–3%` времени GPU.
2. **Один PR = одно изолированное изменение:**
   - Держаться в пределах `<= 15` файлов и `<= 600` строк; не смешивать пресеты, дефолты и ядра.
   - Новые возможности — через интерфейсы `engine/include/tundra/` и за явным opt-in флагом; не засорять общие горячие пути.
   - Тестировать отдельно: `unset`, `off` (`=0`), `exact`, `fast`, `STRATA_SM89_PERF=0`, `STRATA_DEFAULTS=026`; явные флаги пользователя всегда имеют приоритет.
3. **Честная валидация и бенчмаркинг (`scripts/ab_tundra.py`, `tundra-abba-v2`):**
   - Перед любым GPU-прогоном на `srv-test` выгружать активные модели (`GET http://127.0.0.1:9292/unload` для `llama-swap`) и проверять `nvidia-smi`.
   - Использовать однодневные последовательности **A-B-B-A** (`A` = точный `upstream/main` SHA, `B` = кандидат на том же SHA), фиксировать SHA-256 бинарников, телеметрию GPU (`clocks`/`temp`/`power`), `median ± MAD` (порог значимости `>= 2%` и `>= 2×MAD`), разделять cold и warm запросы, проверять паритет ответов и `finish_reason`.
   - Для Tier 3 (дефолты, численно-неточные правки) прогонять `scripts/canary_quality.py` (smoke parity + loop detector + 5-needle 128K).
   - После каждого эксперимента добавлять строку в [EXPERIMENTS.md](EXPERIMENTS.md) (включая `Kill`).
4. **Обязательные гейты перед `Ready`:**
   - `tools/check_no_ggml.py --sources`, `downstream/gate/check_licenses.py`, `downstream/sync/modular_check.py`, `downstream/ci/validate.py`, `downstream/profiles/validate.py`.
   - `tools/check_no_mmq.py <binary>` на каждом собранном бинарнике.
   - CPU unit-тесты (`nv_defaults_test`, `adapt_fetch_default_test`, `rtx30_switch_test`, `rtx30_firstuse_test`) и `pytest`.
5. **Публикация в GitHub и коммиты в `benchmark-models`:**
   - Для `gh pr/issue create|edit|comment` (Windows PowerShell 5.1) всегда записывать текст в UTF-8 файл в `pr-bodies/` и передавать через `--body-file`.
   - Для коммитов в `benchmark-models`: автор и коммиттер `Realmagnum <realmagnum@gmail.com>`, соблюдать правила маскирования из [../AGENTS.md](../AGENTS.md), перед коммитом прогонять `python scripts/check_links.py` и `python scripts/publish_check.py --tree main`.
