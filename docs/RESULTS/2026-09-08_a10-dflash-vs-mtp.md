# A10 — DFlash против MTP на Qwen3.6-35B-A3B (2026-09-08)

## Цель
Сравнить новый `draft-dflash` с текущим `draft-mtp` на одной модели Qwen3.6-35B-A3B и определить рабочий максимум блока.

## Стенд и конфигурация
- RTX 4060 Ti 16 GB, CUDA 12.8, GPU clock locked 2800 MHz.
- Runtime: mainline build `458681e` (build 51).
- Target: `Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf`.
- MTP draft: `Qwen3.6-35B-A3B-MTP-UD-Q3_K_XL.gguf`.
- DFlash draft: `Qwen3.6-35B-A3B-DFlash-Q8_0.gguf` из `williamliao/Qwen3.6-35B-A3B-DFlash-GGUF`.
- `-ngl 999 -ngld all -fa on -np 1 -t 12 -b 2048 -ub 512`.
- KV `q4_0`, raw `/completion`, temperature 0, seed 7, 200 generated tokens.
- 4 одинаковых коротких coding/technical промпта на конфигурацию.

## Важная совместимость GGUF
Первый найденный файл из `abhinand/Qwen3.6-35B-A3B-DFlash-GGUF` (514,682,208 bytes) не загрузился:

```text
DFlash model requires 'target_layers' in GGUF metadata
```

Это старый формат метаданных. Использован исправленный файл из `williamliao` (421,060,896 bytes), который корректно загрузился текущим mainline loader и сообщил `block_size=16`, `n_extract=8`.

## Результаты, context 64k

| Конфигурация | VRAM | TG, t/s | Acceptance |
|---|---:|---:|---:|
| Baseline, без speculation | 12710 MiB | **85.90** | - |
| MTP n3 | 15784 MiB | **73.40** | 0.58-0.84 |
| DFlash n4 | 14678 MiB | **145.15** | 0.43-0.80 |
| DFlash n8 | 14923 MiB | **126.25** | 0.26-0.62 |
| DFlash n15 | 15371 MiB | **103.12** | 0.12-0.36 |

Средние значения по 4 промптам. Для этих коротких запросов MTP-результат нестабилен по workload, но DFlash n4 выигрывает у него на каждом среднем сравнении. DFlash n8 и n15 теряют скорость из-за падения acceptance и лишней работы draft.

## Проверка DFlash n4 на context 262k

6 последовательных запросов, тот же target/draft/runtime:

- VRAM при старте: 15938 MiB.
- TG: 153.56, 106.13, 147.11, 108.59, 105.66, 111.12 t/s.
- Среднее: **122.03 t/s**.
- Все 6 запросов завершены, ошибок/крашей нет.
- Лог подтверждает `draft acceptance` 0.42-0.80.

## Вердикт
1. **DFlash n4 — рекомендованный режим** на этом железе и workload: 145.15 t/s @64k, 122.03 t/s @262k.
2. DFlash n4 быстрее MTP n3: `145.15 / 73.40 = 1.98x` на 64k при этом A/B.
3. DFlash n4 быстрее baseline: `145.15 / 85.90 = 1.69x` на 64k. Это end-to-end decode throughput, не качество draft: target остаётся источником финальных токенов.
4. DFlash n8/n15 не рекомендованы: acceptance падает, а средняя TG ниже n4.
5. Для длинного контекста 262k DFlash n4 остаётся стабильным и даёт **122.03 t/s**.
6. Не использовать `abhinand`-файл без дополнительной конвертации/исправления metadata; он несовместим с текущим loader.

## Практический запуск

```bat
llama-server.exe ^
  -m Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf ^
  -md Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf ^
  --spec-type draft-dflash ^
  --spec-draft-n-min 1 --spec-draft-n-max 4 ^
  --spec-draft-ngl all ^
  -ngl 999 -c 262144 -np 1 ^
  -ctk q4_0 -ctv q4_0 -fa on ^
  -t 12 -b 2048 -ub 512 --jinja
```

## Данные
- `scripts/a10_sweep_results.jsonl`
- `scripts/a10_baseline_64k.log`
- `scripts/a10_mtp_n3_64k.log`
- `scripts/a10_dflash_n4_64k.log`
- `scripts/a10_dflash_n8_64k.log`
- `scripts/a10_dflash_n15_64k.log`
- `scripts/a10_dflash_n4_262k.log`
- `scripts/a10_dflash_sweep.py`
- `scripts/a10_dflash_262k_probe.py`

A10 закрывает прежнюю задачу B5: DFlash2 доступен для Qwen3.6, но не для Gemma4 generic MTP-пары.
