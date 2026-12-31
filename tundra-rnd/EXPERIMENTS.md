# Реестр гипотез и экспериментов (`tundra-rnd`)

Единый журнал всех проверенных гипотез, включая отрицательные и шумные результаты. Каждая завершённая серия замеров фиксируется одной строкой со ссылкой на компактный JSON-артефакт в `evidence/`.

## Легенда вердиктов

- **MERGED** — принято в `alesha-pro/Tundra`.
- **PR Ready** — все гейты пройдены, эффект подтверждён, `sm_86` не сломан.
- **Draft** — нужен дополнительный гейт/доказательство (см. примечание).
- **Kill** — отрицательный или шумный результат (`< 2%` или `< 2×MAD`, либо регрессия качества); ветка закрыта, повторно не проверять без смены условий.

## Журнал

| ID | Дата | Base SHA | Эшелон | PR / Ветка | Гипотеза | SpillGate `sm_86` | Дельта PP / TG (`sm_89` 16 GB) | Паритет / Качество | Вердикт | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| `EXP-001` | 2026-12-28 | `v0.2.1` | Tier 2 | `#5` | Разрешить `--lookup-max-t 12` на wide CUDA builds (`STRATA_WINDOW_MAX_T >= 12`) | N/A (host) | Подтверждена работа lookup-окна 12 | `exact` | **MERGED** (`972e020ee`) | — |
| `EXP-002` | 2026-12-30 | `0ffceb1fd` | Tier 2 | `#8` (`pr/ada-sm89-preset-and-mmvq`) | Минимальный CMake-пресет `ada-89` + `overlay.cmake` без правок `sm_86` | N/A (CMake) | Сборка `89-real` + 4 таргета | `CLEAN` (`check_no_mmq`) | **PR Ready** (согласовать с `#53`) | [patch](patches/01-pr8-ada89-preset.patch) |
| `EXP-003` | 2026-12-30 | `0ffceb1fd` | Tier 1 | `#7` (`pr/ada-sm89-rtx30-exact`) | Фикс init-order + динамический `nvml.dll` и точный `rtx30` gate | **0 новых spill'ов** | Нейтрально (исправление корректности) | `exact` + матрица env | **PR Ready** | [abba](evidence/pr7-abba-20261230.json), [spillgate](evidence/pr7-sm86-spillgate-20261230.json) |
| `EXP-004` | 2026-12-30 | `0ffceb1fd` | Tier 2 | `#55` (`pr/ada-sm89-cpu-iq-exact1`) | Ускорение CPU IQ-путей при `exact=1` под спиллом экспертов | N/A (CPU) | **TG `+1.9% .. +4.2%`** под спиллом | `exact` (SHA-256 совпал) | **PR Ready** | [spill](evidence/pr55-cpu-iq-spill-20261230.json), [16g](evidence/pr55-cpu-iq-16g-20261230.json) |
| `EXP-005` | 2026-12-30 | `0ffceb1fd` | Tier 3 | `#6` (`pr/ada-sm89-defaults`) | Перевести `W8A8` в opt-in на `sm_89` по аналогии с `#10804` на `sm_86` | N/A (defaults) | **PP `-3.9% .. -5.7%`** при выкл. `W8A8` | Нет 128K multi-needle на `sm_89` | **Draft** (ждёт `canary_quality.py` 128K) | [247k](evidence/pr6-w8a8-247k-20261230.json), [agent](evidence/pr6-w8a8-agent-20261230.json), [quality](evidence/pr6-w8a8-quality-20261230.json) |
| `EXP-006` | 2026-12-30 | `0ffceb1fd` | Tier 3 | `#54` (`pr/ada-sm89-mmvq-l2-ad106`) | `ad102_b6_on` + AD106 `MMVQ_IL` для ускорения декода | Требуется после фикса `IlIQ4XS` | Нейтрально на `IQ3_XXS`; нужно замерить K-quant | Блокер: `IlIQ4XS` vs `IQ4XSTraits` | **Draft** (ждёт PR-A `IlIQ4XS` + K-quant A-B-B-A) | [abba](evidence/pr54-mmvq-abba-20261230.json) |
| `EXP-007` | 2026-12-30 | `0ffceb1fd` | Tier 3 | `#56` (`pr/ada-sm89-adapt-fetch-16g`) | Включить `STRATA_ADAPT_FETCH=2` по умолчанию на 16 GiB `sm_89` | N/A (defaults) | **TG `-1.92%`** на `diff-edit` | **Регрессия:** `finish_reason=length` на `json-write` (петля) | **Kill** (закрыть PR; оставить opt-in) | [abba](evidence/pr56-adapt-fetch-16g-20261230.json) |
