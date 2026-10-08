# C25 — A/B-тест speculative decoding для Mirai-S на mirai-s-ada

**Дата:** 2026-10-08  
**Хост:** `srv-test`, RTX 4060 Ti 16 GB, Windows 11  
**Модель:** Qwen3.8-27B-S-mirai, 2.4-bit Trellis  
**Runtime:** `mirai-s-ada` (`llama-server.exe`)  
**Тип нагрузки:** фиксированная задача Refactor/Agentic, prompt 29,682 токена, `temperature=0`, `seed=42`, максимум 150 выходных токенов. TG — `predicted_per_second` из ответа сервера.

## Краткий результат

На этом коротком тесте увеличение `--spec-draft-n-max` вместе с увеличенным `--spec-draft-window` устранило отставание гибрида: лучший повторяемый результат — **167.46 tok/s** при acceptance **82.0%** (`137/167`). Контрольный старый C22 runtime показал 161.14 tok/s (85.5%, `141/165`). Это сравнение одного типа нагрузки и одного prompt, не доказательство превосходства во всех сценариях.

## Результаты A/B

| Вариант | Конфигурация | TG tok/s | Acceptance | Draft / accepted |
|---|---|---:|---:|---:|
| A | ADA combo, nmax=3, window=16K, m=24, с CVEC | 60.48 | 73.9% | 138 / 102 |
| B | То же, без runtime CVEC | 60.82 | 73.9% | 138 / 102 |
| C | То же, без tail draft | 60.58 | 73.9% | 138 / 102 |
| D | Только `ngram-simple`, n=4/m=24 | 43.45 | 80.5% | 123 / 99 |
| E | ADA combo, nmax=5, m=64 | 82.99 | 74.5% | 157 / 117 |
| F | C22 old runtime, combo, nmax=3 | 161.14 | 85.5% | 165 / 141 |
| G | ADA combo, nmax=7, m=64 | 105.48 | 77.6% | 161 / 125 |
| H | ADA combo, nmax=10, m=64 | 130.39 | 78.6% | 168 / 132 |
| I | Только `ngram-mod` | 50.98 | 100% | 99 / 99 |
| J | ADA combo, nmax=12 | 124.27 | 67.0% | 197 / 132 |
| K | ADA combo, nmax=13 без увеличенного окна | 113.95 | 58.7% | 223 / 131 |
| L | ADA combo, nmax=15, window=32K, m=64 | 167.10 | 82.0% | 167 / 137 |
| M | Повтор L | **167.46** | 82.0% | 167 / 137 |

## Выводы

1. В паре A/B отключение `--control-vector-scaled` и `--cvec-mode project` изменило TG только на 0.34 tok/s, acceptance не изменился. На данном prompt измеримого конфликта CVEC с Prompt Lookup не обнаружено.
2. Изменение `--spec-draft-n-max` — существенный рычаг: 3→5→7→10 подняло измеренный TG с 60.48 до 130.39 tok/s. При nmax=12/13 без корректно подобранного окна скорость и acceptance ухудшились: больше draft-кандидатов само по себе не гарантирует ускорения.
3. Два прогона с nmax=15 и `--spec-draft-window 32768` дали 167.10 и 167.46 tok/s с одинаковым acceptance. Это повторяемость в двух прогонах, но не полноценный многократный статистический benchmark.
4. Попытка `--spec-draft-window 65536` не завершилась штатно, поэтому по ней нельзя утверждать, что окно 64K само вызывает freeze или медленнее. Нужен повтор с исправленной диагностикой/таймаутами.
5. Результаты относятся к кодовому Refactor prompt около 30K и короткому выходу до 150 токенов. Они не подтверждают эту же скорость при 45K/64K/107K контексте, свободном reasoning, ненулевой temperature или длинной генерации.

## Настройка для проверки

```text
--spec-type draft-mtp,ngram-simple
--spec-draft-n-max 15
--spec-draft-window 32768
--spec-ngram-simple-size-n 4
--spec-ngram-simple-size-m 64
```

Остальные основные параметры текущей службы: `-c 262144 -ctk q4_0 -ctv q4_0 --kv-vram-cells 180000 --spec-draft-n-max-tail 2 --kq-mask-packed -b 2048 -ub 1024 -ngl 99 -fa on -np 1`.

## Ограничения и следующий benchmark

Перед тем как считать это окончательным универсальным production optimum, повторить лестницу 32K/45K/64K/107K минимум на двух типах нагрузки (refactor и free logic), собирать wall-clock TG отдельно от TTFT/prefill, acceptance, VRAM, GPU power, и проверить длинный output. Прогон с window=64K не использовать как результат — он не дал валидной записи.

## Артефакты

- Harness: `scripts/ab_ngram.py` (на стенде `D:\!Projects\mirai-s-ada\scripts\ab_ngram.py`)
- Raw A/B log: `scripts/ab_ngram.jsonl` на стенде
- Рабочий launcher: `scripts/launch_hybrid_11200.ps1`
