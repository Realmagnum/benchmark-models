# C18 — DFlash2 против DFlash на Qwen3.6-35B-A3B UD-Q3_K_XL

Дата: 2026-09-30. Итог: **DFlash2 не заменяет DFlash n4 как режим по умолчанию для длинного контекста.** Он выигрывает на 64k, но заметно и нестабильно проигрывает при выделенном 131k контексте.

## Конфигурация

| Компонент | Значение |
|---|---|
| Target | `Qwen3.6-35B-A3B-MTP-UD-Q3_K_XL.gguf` |
| Контроль | `Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf`, `draft-dflash`, n=4 |
| Кандидат | `Qwen3.6-35B-A3B-DFlash2-Q8_0.gguf`, SHA-256 `ad3dcf05110fc722f9b4904bc280772078192de14f4f98d479c4b28d8ddadd26` |
| Исходный DFlash2 | revision `51ef7b6923ad6c14cb1bb41c37a9041446496ab6`; SHA-256 `d1f16c0ff85afbe6166fabfae998af3ec16fa11da87da4391b5e0e0a7c796a4d` |
| Runtime | llama.cpp `458681e`, CUDA 12.8, `sm_89` |
| Общие флаги | q4_0 KV, `--fit on`, `-np 1`, temperature=0, seed=7, GPU clock lock 2800 MHz |
| Нагрузка | четыре одинаковых коротких technical/coding prompt, 200 generated tokens на конфигурацию |

DFlash2 успешно сконвертирован (96 tensors, 559.5 MB), загружен с Q3 target и прошёл smoke без fallback. Loader определил DFlash2 с block size 8; у контрольного DFlash block size 16.

## Sweep DFlash2, 64k

| n-max | Средняя TG, t/s |
|---:|---:|
| 2 | 67.20 |
| **3** | **70.04** |
| 4 | 68.79 |
| 5 | 68.06 |
| 6 | 64.00 |
| 7 | 60.20 |
| 8 | 60.20 |

Для честного A/B выбран максимум по средней TG: DFlash2 n=3.

## A/B

| Выделенный контекст | Режим | Средняя TG, t/s | Draft acceptance | VRAM, MiB (start/final) |
|---:|---|---:|---:|---:|
| 64k | DFlash n4 | 65.36 | 0.5908 | 15930 / 15959 |
| 64k | DFlash2 n3 | **70.51** | **0.7233** | 15465 / 15547 |
| 131k | DFlash n4 | **63.90** | 0.6006 | 15897 / 15895 |
| 131k | DFlash2 n3 | 41.16 | **0.7167** | 15493 / 15403 |

На 64k DFlash2 даёт **+7.9%** относительно контроля и примерно на 0.4 ГБ меньше VRAM. На 131k он даёт **-35.6%**: четыре TG-результата — 65.08, 22.16, 16.27 и 61.11 t/s, тогда как контроль держит 66.94, 58.54, 67.46 и 62.66 t/s. Acceptance взят из server log: completion JSON его не возвращает.

В 131k тесте контекст был выделен через `-c 131072`; сами prompt оставались короткими. Это не замер prefill на фактически заполненных 131k, но уже достаточный практический сигнал нестабильного decode при long-context allocation.

## Решение и границы результата

Критерий скорости на 64k формально выполнен, но заменять DFlash нельзя: long-context allocation даёт существенную регрессию и большую вариативность. **Оставить DFlash n4 основным режимом.** DFlash2 n3 допустим только для отдельных коротких запросов как эксперимент, не как production/default профиль.

NIAH 65/131/196/245k, HumanEval, agentic stress и LiveCodeBench Lite 50 для DFlash2 не запускались: кандидат не прошёл практический long-context gate. Это не утверждение о деградации качества — финальные токены в speculative decoding подтверждает target, — а ограничение квалификации после performance failure. Existing DFlash coverage остаётся действующей.

## Артефакты

- `scripts/c18_dflash2_vs_dflash.py` — воспроизводимый runner.
- `scripts/c18_dflash2_vs_dflash_results.json` — измерения и параметры запросов.
- `scripts/c18_dflash*_64k.log`, `scripts/c18_dflash*_128k.log` — loader, TG и acceptance.
