# Инженерные стандарты и чеклист PR для `alesha-pro/Tundra`

Операционный чеклист на основе `CONTRIBUTING.md` (`upstream/main`), практических ревью `alesha-pro` (`#6`, `#7`, `#8`, `#19`, `#53`) и [METHODOLOGY.md](METHODOLOGY.md).

---

## 1. До начала кода (Отбор и Kill-fast)

- [ ] Проверить открытые и закрытые Issues/PR в `alesha-pro/Tundra` на пересечения.
- [ ] Присвоить задаче ID (`EXP-NNN`) и эшелон (`Tier 1` / `Tier 2` / `Tier 3` по [METHODOLOGY.md](METHODOLOGY.md)).
- [ ] Один PR = одно изолированное изменение. Порог без предварительного согласования в Issue: **<= 15 файлов и <= 600 изменённых строк**.
- [ ] Формат заголовка: `[Engine]`, `[GUI]`, `[TUI]`, `[Benchmark]`, `[Docs]` или `[Other]`.
- [ ] Не трогать общие горячие пути (`generate.cpp`, GGUF loader, KV/prefix cache, expert cache) для аппаратных воркэраундов; новые функции — через `engine/include/tundra/` и за явным opt-in флагом.
- [ ] Любой предлагаемый дефолт остаётся **opt-in**, пока нет прямого доказательства (A-B-B-A + `canary_quality.py`).
- [ ] Перед правкой CUDA-ядер (`.cu`) сделать короткий триаж через `scripts/nsys_triage.ps1`: **не оптимизировать ядра с долей `< 2–3%` суммарного времени GPU**.

## 2. Изоляция `sm_86` и уважение пользовательских флагов

- [ ] Поведение `sm_86` (Ampere) не меняется (если PR не чинит баг на `sm_86` напрямую).
- [ ] Проверены отдельно все режимы: `unset` (чистое окружение), `off` (`=0`), `exact`, `fast`, `STRATA_SM89_PERF=0`, `STRATA_DEFAULTS=026`.
- [ ] Явные переменные окружения и CLI-флаги пользователя **всегда** побеждают эвристики.
- [ ] Проверены объёмы VRAM **8, 12, 16, 20, 24, 32 GiB** в unit-тестах (`nv_defaults_test`, `adapt_fetch_default_test`, `rtx30_switch_test`, `rtx30_firstuse_test`).

## 3. Обязательные автоматические проверки

### Репозиторные гейты (из корня `D:\!Projects\Tundra`)
```powershell
python tools/check_no_ggml.py --sources
python downstream/gate/check_licenses.py
python downstream/sync/modular_check.py
python downstream/ci/validate.py
python downstream/profiles/validate.py
python -m pytest tools/ampere_gate downstream
python -m pytest terminal/tests/terminal terminal/serve/
```

### Сборка и CUDA-гейты (на `srv-test`, CUDA 12.8.93, MSVC 19.44)
- [ ] Сборка `sm_86` (`ampere-first`) + `cmake --build <dir> --target SpillGate` → **0 новых регистровых spill'ов** относительно `upstream/main`.
- [ ] При изменении модулей: `cmake --build <dir> --target ModularSpillGate` → **0 новых spill'ов**.
- [ ] Сборка целевой архитектуры (`89-real`) + все затронутые CPU unit-тесты (`rc=0`).
- [ ] `python tools/check_no_mmq.py <binary>` на каждом собранном бинарнике → `CLEAN`.
- [ ] Для правок CUDA-ядер: `mmvq_il_parity.exe` / профильный тест паритета.

## 4. Протокол бенчмаркинга (`scripts/ab_tundra.py`, `tundra-abba-v3`, исторические прогоны — v2)

- [ ] **A** = точный `upstream/main` SHA, **B** = кандидат поверх этого же SHA. Зафиксированы SHA-256 обоих бинарников.
- [ ] Повторная последовательность **A-B-B-A в один день** при идентичных условиях.
- [ ] GPU до и после каждого прогона свободна (выгружены `llama-swap` и любые модели).
- [ ] Чистое окружение (срезаны все сторонние `STRATA_*`, `CUDA_MODULE_LOADING`, `GGML_*`) + изолированный `STRATA_DRAFT_COSTS_DIR` на каждый запуск.
- [ ] Зафиксирована телеметрия GPU (`clocks.gr`, `clocks.mem`, `temperature.gpu`, `power.draw`, `peak_mib`) и при возможности `--lock-clocks`.
- [ ] Разделены cold load (до health), прогрев и warm запросы. Проверены `STRATA_MANIFEST`, фактические флаги, сопоставимость токенов, слоты экспертов и `total_s`.
- [ ] Расчёт через **`median ± MAD`** и робастный CV (`cv_pct`). Проходной порог для speed-PR: прирост **`>= +2.0%` И `>= 2.0 × MAD%`** без регрессии на других шагах.
- [ ] Проверены паритет ответов (`answer_sha16`, `tool_calls_sha16`) и `finish_reason`.
- [ ] Для Tier 3 (численно-неточные изменения и дефолты): прогон `scripts/canary_quality.py` (smoke parity + loop detector + 5-needle 128K recall).

## 5. Фиксация итогов и публикация PR

- [ ] Сохранить компактный JSON-отчёт в `evidence/`, добавить строку в [EXPERIMENTS.md](EXPERIMENTS.md) (включая `Kill` при отрицательном/шумном результате).
- [ ] Использовать шаблон `.github/pull_request_template.md`: `## Problem and result`, `## Related issue`, `## Scope and cleanroom`, `## Validation` (`**Passed:**`, `**Failed:**`, `**Not run:**`), `## Quality and parity`.
- [ ] Записывать все тексты в UTF-8 файлы в `pr-bodies/` и передавать только через `--body-file` (никогда не передавать Markdown/бэктики в аргументах PowerShell).
- [ ] После публикации проверить через `gh pr view`: `ctrl=0`, чётные backticks, `mergeable=MERGEABLE`.
- [ ] Если есть непроверенные условия, незакрытые вопросы или нейтральный/спорный эффект — держать PR в **Draft** или закрыть (`Kill`).
