# B18 — свежий ik_llama, defer-ple и CUDA graphs на Windows (2026-09-08)

## Цель
Проверить, дают ли свежий ik_llama, `--defer-ple` и включённые CUDA graphs выигрыш на родном IQ4_KS-кванте.

## Конфигурация
- RTX 4060 Ti 16 GB, CUDA 12.8, GPU clock locked 2800 MHz.
- Target: `Qwen3.8-27B.i1-IQ4_KT-attn_qkv-IQ4_KS.gguf` (14.76 GB).
- Context 65536, KV q4_0, `-ngl 999 -fa on -t 12 -b 2048 -ub 512 -np 1`.
- Raw `/completion`, temperature 0, seed 7, 200 generated tokens.
- 4 одинаковых coding/technical промпта на конфигурацию.

## Runtime

| Runtime | Commit | Особенность |
|---|---|---|
| Старый | `8337e4c` (version 1, 2026-08-15) | рабочий предыдущий билд |
| Свежий | `fe215a8` (version 374) | `--defer-ple`, обновлённые CUDA graphs и другие изменения |

Свежий runtime собран в отдельном worktree `runtime-ik-fresh`; старый `runtime-ik` не изменён.

## Результаты

| Конфигурация | VRAM | TG mean |
|---|---:|---:|
| Старый `8337e4c`, без `defer-ple` | 15302 MiB | **18.35 t/s** |
| Старый `8337e4c`, с `defer-ple` | — | **не стартует**: `unknown argument` |
| Свежий `fe215a8`, без `defer-ple` | 15309 MiB | **18.39 t/s** |
| Свежий `fe215a8`, с `defer-ple` | 15312 MiB | **18.39 t/s** |

Свежий билд против старого: примерно **+0.2%**, что находится в пределах погрешности. `defer-ple` не изменил ни VRAM, ни TG.

## Причина отсутствия эффекта
В `--help` нового билда опция явно помечена как `(Linux)`. На Windows она принимается, но per-layer token embedding не даёт измеримого выигрыша: VRAM различается на 3 MiB, TG совпадает.

## Вердикт
1. **B18 закрыта отрицательно для Windows:** обновляться на ik_llama `fe215a8` ради `--defer-ple` не нужно.
2. Свежий билд безопасен и функционально работает на IQ4_KS, но ускорения на данной конфигурации не дал.
3. CUDA graphs уже включены в обоих рабочих режимах; отдельного тумблера `--cuda-graphs` в проверенной Windows CLI нет.
4. Основной стек остаётся mainline `458681e` + DFlash n4 для Qwen3.6. ik_llama сохраняется только для native IQ4_KS/IQ4_KT-квантов.
5. Старый runtime сохранять для rollback; свежий `runtime-ik-fresh` оставить как экспериментальный.

## Данные
- `scripts/b18_results.jsonl`
- `scripts/b18_old_nodefer.log`
- `scripts/b18_old_defer.log`
- `scripts/b18_new_nodefer.log`
- `scripts/b18_new_defer.log`
- `scripts/b18_ik_ab.py`
