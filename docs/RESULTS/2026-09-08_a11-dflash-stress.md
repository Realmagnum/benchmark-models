# A11 — DFlash n4: большие тексты, реальные контексты, HumanEval и агентский стресс

Дата: 2026-09-08  
Стенд: RTX 4060 Ti 16 GB, CUDA 12.8, locked clock 2800 MHz, 64 GB RAM.  
Runtime: llama.cpp build `458681e` (build 51).  
Target: `Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf`.  
Draft: `Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf`.  
Параметры: `-c 262144 -np 1 -ctk q4_0 -ctv q4_0 -fa on -ngl 999 -ngld all`, DFlash `n-max=4`.

## Цель

Проверить DFlash n4 не только на коротких промптах, а на:

1. больших текстах с needle retrieval;
2. реальном достижимом размере контекста;
3. стандартном coding benchmark — canonical HumanEval subset;
4. локальном агентском стресс-наборе проекта.

## Как фиксировался реальный контекст

Для каждого запроса сохранялся `usage.prompt_tokens` из ответа `/v1/chat/completions`. Это фактическое число токенов, обработанное сервером, а не номинальное значение `-c`.

Дополнительно сохранён `scripts/a11_niah_real_server.log` с построчным prompt processing timing llama.cpp и `scripts/a11_niah_real_results.json` с ответами, latency, VRAM и pass/fail.

## Long-context needle retrieval — финальный валидный прогон

В corpus вставлялся уникальный факт в середину synthetic telemetry archive:

```text
NEEDLE target=N code=CODE-N owner=Ksenia checksum=N+314
```

На каждом уровне модель должна была вернуть код, владельца и checksum.

| Номинальная цель | Фактический prompt_tokens | Latency | VRAM | Результат |
|---:|---:|---:|---:|---|
| 65,536 | **66,716** | 46.43 s | 15,768 MiB | PASS |
| 131,072 | **133,533** | 116.00 s | 15,791 MiB | PASS |
| 196,608 | **200,342** | 208.29 s | 15,806 MiB | PASS |
| 245,000 | **249,638** | 331.78 s | 15,828 MiB | PASS |

**Итог:** DFlash n4 корректно обработал реальный prompt до **249,638 токенов** на `-c 262144`; все 4 needle найдены точно. Сервер не падал, VRAM оставалась ниже 16 ГБ.

Примеры ответов:

```text
code=CODE-65536 owner=Ksenia checksum=65850
code=CODE-131072 owner=Ksenia checksum=131386
CODE-196608 Ksenia 196922
CODE-245000 Ksenia 245314
```

Для самой большой точки server log показывает prompt processing примерно 250k токенов; это подтверждает фактический размер, а не только расчёт корпуса.

### Что не засчитывается

Первый вариант генератора корпуса был откалиброван неверно: записи оказались намного длиннее ожидаемого, и сервер корректно отклонил запросы на 2.4M–9M токенов как превышающие 262144. Эти попытки не входят в таблицу. После калибровки повторный прогон дал значения выше и был полностью успешен.

## Canonical HumanEval subset

Использован официальный `openai/human-eval` JSONL, скачанный из актуального gzip-источника GitHub и распакованный в `scripts/HumanEval.jsonl`.

Прогнан детерминированный subset из 10 задач: индексы `0, 1, 2, 5, 10, 20, 30, 40, 50, 100`.

**Результат: 9/10 passed.**

| Task | Result |
|---|---|
| HumanEval/0 | PASS |
| HumanEval/1 | PASS |
| HumanEval/2 | PASS |
| HumanEval/5 | PASS |
| HumanEval/10 | PASS |
| HumanEval/20 | PASS |
| HumanEval/30 | PASS |
| HumanEval/40 | FAIL — indentation error in generated code |
| HumanEval/50 | PASS |
| HumanEval/100 | PASS |

Harness перед `exec` добавляет `from typing import *`, чтобы типовые аннотации `List`/`Tuple` не превращали корректные решения в ложные failures.

Это **10-task subset**, а не официальный полный HumanEval pass@1 leaderboard score.

## Наш агентский стресс-набор

Использована существующая наработка `evaluate_model.py`, адаптированная к текущему DFlash-серверу:

| Тест | Результат |
|---|---|
| Multi-parameter tool call | FAIL — модель не выдала требуемый tool call/аргументы |
| Aider-style search/replace diff | PASS |
| Strict raw JSON | PASS |

Итог: **2/3 passed**.

Это отдельная проверка форматов и tool-use, не часть HumanEval.

## DFlash timing

В long-context server log для реального запроса фиксируются:

- `prompt eval time` и `prompt_n` — фактический prefill;
- `eval time` и `predicted_n` — генерация;
- `draft acceptance` — качество DFlash proposals.

На коротких agentic запросах DFlash acceptance находился примерно в диапазоне 0.4–1.0; на длинных retrieval-запросах target успешно проверял proposals и не допускал потери точности needle-ответов.

## Вывод

1. **DFlash n4 стабильно работает на длинном контексте около 250k токенов** на RTX 4060 Ti 16 GB.
2. Реальный подтверждённый контекст: **249,638 prompt tokens**, 4/4 needle retrieval.
3. На canonical HumanEval subset: **9/10**.
4. На нашем agentic stress-наборе: **2/3**; слабое место — tool calling в raw completion-постановке.
5. Для production-агентского режима нужно использовать chat template/Jinja и проверять tool calling отдельно; raw `/completion`-тест выше намеренно проверяет строгий низкоуровневый формат.
6. Long-context цена существенная: 249.6k prefill занял примерно 332 секунды, но сервер остался стабильным.

## Артефакты

```text
scripts/a11_dflash_stress.py
scripts/a11_dflash_stress_results.json
scripts/a11_followup.py
scripts/a11_followup_results.json
scripts/a11_niah_real.py
scripts/a11_niah_real_results.json
scripts/a11_niah_real_server.log
scripts/a11_dflash_server.log
scripts/HumanEval.jsonl
```
