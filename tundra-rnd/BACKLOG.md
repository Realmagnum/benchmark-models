# Бэклог Tundra R&D для мультиагентного авторесерча

**Срез:** `2027-01-02` · **Upstream:** `alesha-pro/Tundra` `v0.3.2` (`26c83a6f6`) · **Машиночитаемый реестр:** [backlog.json](backlog.json)

Этот файл и [backlog.json](backlog.json) задают единую очередь задач для любого мультиагентного фреймворка (`GVS5H ledger`, `/swarm`, `/teamwork`, планировщик OpenCode или цикл `program.md`). Живая лаборатория авторесерча крутится на `srv-test` в `D:\!Projects\benchmark-models\tundra-rnd` (`campaign.json`, задания OpenCode каждые 6 часов); здесь зафиксирован синхронизированный срез без вмешательства в активный GPU-прогон.

---

## 1. Правила диспетчеризации мультиагентов

1. **Один `GPU-lock`:** на RTX 4060 Ti 16 GB (`srv-test`) одновременно работает только **один** воркер, который собирает CUDA (`nvcc` / `SpillGate`) или гоняет `ab_tundra.py`.
2. **Параллельные `CPU / Git / GitHub`-воркеры:** пока GPU занята, можно параллельно вести `PR-095-FOLLOWUPS` (`#107`, `#108`, `#109`), `WIN-02-CI-PORTABILITY` (`pytest` на Windows / проверка `#112`), разбор логов и `radar.py`.
3. **Стоп-условия перед стартом:**
   - Не повторять гипотезы из раздела «Закрыто и отклонено» без нового контрпримера или смены входных условий.
   - Не склеивать выборки разных SHA (`2c2b251d6` vs `c30b4d86b` vs `26c83a6f6`).
   - Считать эксперимент валидным только после проверки фактической активации пути по `manifest` и `engine.log`.
   - Для `KEEP` по скорости: `2× ABBA`, строгий паритет ответов (`stop`), выигрыш `total_s >= 2%` и `>= 2×MAD`.

---

## 2. Очередь задач по приоритетам

### P0 — Немедленная разблокировка PR и синхронизация базы

| ID | Статус | GPU | Цель и текущий блокер | Критерий готовности |
|---|---|---|---|---|
| `PR-007-HOST-DECOUPLE` | `in_progress` | Да | Довести `#7/host-v1` (`26dfb7ec5`): на `c30b4d86b` `SpillGate` + `ModularSpillGate` уже зелёные (`0` новых spill'ов) и сэкономлено `317.5 MiB` на 128K, но `auto` ABBA дал `bad` (`+3.27%`), а `auto-repeat` — `INCONCLUSIVE`. | Ребейз на `26c83a6f6` (с `+1` счётами `#55`), развязка host policy от `rtx30_q4.hpp`, повтор `SpillGate` и стабильный ABBA, push + ответ `alesha-pro`. |
| `SYNC-BASE-26C83A6F6` | `ready` | Да | Поднять `base` лаборатории с `2c2b251d6` до `26c83a6f6` (`radar --ack` + `integration.py 26c83a6f6 next`) и убрать вытесненный патч `07`. | Пройденные `ada`, `ampere`, `parity` и `2× control` на `26c83a6f6`. |
| `PR-095-FOLLOWUPS` | `in_progress` | Нет (параллельно) | Сопровождать `#107` (Docker), `#108` (README) и `#109` (benchmark bundle) — все три в `OPEN / Ready`, GitHub `SpillGate` `PASS`. | Мерж или быстрый ответ на замечания ревьюера. |
| `WIN-02-CI-PORTABILITY` | `ready` | Нет (параллельно) | Перепроверить `patches/10-windows-ci-portability.patch` и баг `#112` (`ink_attn.cuh` в `rmsnorm_batch_invariance_test`) на `26c83a6f6`. | `pytest tools/ampere_gate downstream` 100% `PASS` на Windows; атомарный PR при воспроизведении. |

### P1 — Активные исследовательские треки (`sm_86` + `sm_89`)

| ID | Статус | GPU | Суть и опора | Критерий готовности |
|---|---|---|---|---|
| `EXP-010-MTP-SUBSET` | `needs_revalidation` | Да | На `sequence` Q4 Cyrillic subset (58 963 ID) дал `-16.17%` (`1.738 → 1.457 s`), но math strict-JSON упал (`0/8`). Проверить non-JSON math, RU prose и code. | `2× ABBA >= 2%` без потери качества на реальных промптах. |
| `EXP-014-FROST-DFLASH2` | `in_progress` | Да | Пакет FROST3.5 пересобран (`3ec676be6`) после сдвига `+32 B`. Прогнать fixed vs adaptive DFlash-2 ABBA и проверить `#110` (pinned memory на Windows). | Завершённый `2× ABBA` и статус `#110`. |
| `EXP-015-AUTO-DRAFTER` | `ready` | Да | После `EXP-014`: сравнить auto MTP/DFlash-2 picker (`d421e099c`) с лучшим фиксированным драфтером. | `2× ABBA >= 2%` или паритет с лучшим fixed. |
| `EXP-018-ISSUE79-RESIDENCY` | `in_progress` | Да | Логи `#79` (RTX 3060) показали, что `+34.7%` байт/слот вызваны сменой пакета. Нужен замер `v0.2.2` vs `v0.3.2` на **одном пакете** на 64K/128K/256K. | Таблица `expert_slots_all`, `kv_resident_cells` и latency. |
| `EXP-030-CPU-IQ-RETEST` | `needs_revalidation` | Да | После мержа `#55` (`7e52affce`) перепроверить `STRATA_CPU_IQ_ALL_EXACT1=0 → 1` на `26c83a6f6` (code/prose/RU/spill, `--pcie-frac 0.25` vs auto). | Подтверждение отсутствия регрессии на `main`. |
| `EXP-038-MOE-LORA-16G` | `ready` | Да | Оценить 3D MoE GGUF LoRA (`--lora` + ordered JSON profiles из `26c83a6f6`) при частичной резидентности на 16 GB. | Замер VRAM, PP/TG и стабильности под спиллом. |

### P2 — Паритет ядер, `#54`, микроархитектура Ada и тюнинг

| ID | Статус | Зависит от | Суть |
|---|---|---|---|
| `EXP-013-IQ4XS-PARITY` | `blocked` | — | Найти zero-spill фикс `IlIQ4XS` vs `IQ4XSTraits` на `sm_86` (либо зафиксировать, что `STRATA_B6_MMVQ_ROWS=1` уже даёт `0 FAIL` по `EXP-025`). |
| `EXP-024-PR54-KQUANT` | `blocked` | `EXP-013-IQ4XS-PARITY` | Найти модель с плотными K-матрицами (`UD-Q4_K_XL-v35` trunk их не использует), проверить `02 + 11` на CUDA + `sm_86` `SpillGate`, решить судьбу `#54` и согласовать `native_mmvq.cu` с `#53`. |
| `EXP-025-B6-AD102` | `ready` | — | Отдельный E2E ABBA для `STRATA_AD102_OPT` / `ad102_b6_on` на AD106 (`32 MiB L2`). |
| `EXP-026-W4A8-PREFILL-SM89` | `ready` | `SYNC-BASE-26C83A6F6` | Узкий opt-in порт `TUNDRA_W4A8_PREFILL=1` (`engine/src/prefill/prefill.cpp`) на `sm_89` (не путать с `#6` `W8A8`): `sm_86` `SpillGate` + 128K recall. |
| `EXP-020-ADAPT-FETCH-FILETIER` | `ready` | — | Проверка `STRATA_ADAPT_FETCH=2` именно на активном **file tier** (12–16 GiB) + диагностика петли `#29`. |
| `EXP-016`, `EXP-017`, `EXP-021`, `EXP-027`, `EXP-028`, `EXP-031` | `ready` | — | Corpus draft, suffix lookup, prefix cache 64K–256K, геометрия CUDA на 34 SM, 32 MiB L2 persistence, размещение PLE. |

### P3 — Сопутствующие движки, новые фичи и автотюнер

- `EXP-032-GLIMMER-WIN-ADA` (`#15`, `#19`, `#52`, `#53`, `#96`, `09229090c`) → `EXP-033-PASTREE16-ADA`, `EXP-034-GLIMMER-PACKED-EMB`.
- `EXP-035-INKLING-PREFILL` (`224908537`), `EXP-036-FLASH-NEXT-DRAFT`, `EXP-037-KVARN-REVIEW` (`#63–#68`).
- `EXP-039-MULTISLOT-16G`, `EXP-040-AUTOTUNE-ADA`, `EXP-022-QUANT-MATRIX`, `EXP-029-FP8-PREFILL-PR53`.

---

## 3. Закрыто, отклонено и вытеснено upstream (не повторять)

- **`#5` (`EXP-001`), `#8` (`EXP-002`), `#55` (`EXP-004`), `#93`:** приняты в `alesha-pro/Tundra`.
- **`#6` (`EXP-011-W8A8`) — CLOSED / `KILL`:** на 131 063 токенах `W8A8` on и off дали `5/5` фактов в `8/8` идентичных строгих JSON (`stop`), а отключение замедлило ответ на `+7.09%` (`38.583 → 41.319 s`).
- **`#56` (`EXP-007`) — CLOSED / `INVALID`:** в resident RAM движок сам отключал `STRATA_ADAPT_FETCH`; честная проверка перенесена в `EXP-020-ADAPT-FETCH-FILETIER`.
- **`07-wide-lora-scope.patch` (`WIN-01`) — `SUPERSEDED`:** точный diff принят в `03983ee11`.
- **`08-iq4-xs-il-parity.patch` (`EXP-013/v1`) — `KILL`:** сломал `T=1` и добавил 3 spill'а на `sm_86`.
- **`EXP-019` (CPU pool 5 vs 6 на i5-12500) — `INCONCLUSIVE`:** `+1.77%` при пороге MAD `2.91%`.
- **Сборка `TUNDRA_MODULAR=ON` на Windows:** уже работает и проходит `ModularSpillGate` (`130` entries, `0` нарушений) на MSVC `19.44` + CUDA `12.8.93`.
