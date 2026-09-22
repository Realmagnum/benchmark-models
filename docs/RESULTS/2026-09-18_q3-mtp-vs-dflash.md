# Qwen3.6 UD-Q3_K_XL: MTP n3 vs DFlash n4

## Verdict

На RTX 4060 Ti 16 GB и одинаковой агентской нагрузке DFlash n4 — практический победитель: средний TG на коротких coding/technical prompts выше в 3.56 раза (`74.28` против `20.90` t/s), а NIAH проходит на всех четырёх контрольных длинах до 245k. MTP n3 сохраняет более высокую среднюю acceptance на коротких prompts (`0.7437` против `0.6991`), но это не превращается в throughput.

Качество агентских тестов в этом прогоне одинаковое: `2/3` у обоих. На HumanEval MTP n3 получил `6/10`, DFlash n4 — `4/10`; это малый выбор из 10 задач и не следует трактовать как общий quality benchmark.

## Стенд и честность A/B

- GPU: NVIDIA GeForce RTX 4060 Ti, 16 GiB.
- Runtime: llama.cpp `458681e`, CUDA `12.8`.
- GPU clock lock: `2800 MHz`.
- Target для обоих режимов: `Qwen3.6-35B-A3B-MTP-UD-Q3_K_XL.gguf`.
- KV cache: `q4_0`.
- Context: `262144`, `--fit on`, `-np 1`.
- Общие параметры: `-t 12 -b 2048 -ub 512 --jinja`, seed `7`, temperature `0`, thinking disabled.
- MTP: native target как `draft-mtp`, `nmax=3`.
- DFlash: `Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf` как `draft-dflash`, `nmax=4`.
- После завершения прогона DFlash выгружен: live GPU check показал `391 MiB` занятой VRAM и отсутствие активного llama-server.

## Результаты

| Метрика | MTP n3 | DFlash n4 |
|---|---:|---:|
| Short prompts: средний TG | 20.90 t/s | **74.28 t/s** |
| Short prompts: средняя acceptance | **0.7437** | 0.6991 |
| NIAH 65k | PASS | PASS |
| NIAH 131k | PASS | PASS |
| NIAH 196k | PASS | PASS |
| NIAH 245k | timeout | **PASS** |
| HumanEval subset | **6/10** | 4/10 |
| Agentic stress | 2/3 | 2/3 |
| Multi-param tool call | FAIL | FAIL |
| Aider diff patch | PASS | PASS |
| Strict JSON | PASS | PASS |

### DFlash throughput by prompt

`83.06`, `61.71`, `81.46`, `70.88` t/s; среднее `74.28` t/s.

### MTP throughput by prompt

`22.82`, `18.56`, `20.79`, `21.41` t/s; среднее `20.90` t/s.

### NIAH

DFlash сохраняет точный retrieval на 65,536 / 131,072 / 196,608 / 245,000 target tokens. MTP также проходит первые три длины, но запрос на 245k завершился `TimeoutError` в исходном harness; это не следует считать quality failure, но для практического режима это ограничение.

## Ограничения

- HumanEval — canonical subset из 10 задач, не полный benchmark.
- Agentic stress содержит только три сценария; failure multi-param tool call воспроизводится у обоих режимов.
- Короткие prompts — throughput workload, а не измерение prefill на длинном контексте.
- MTP и DFlash используют разные draft-модели по необходимости архитектуры; target, runtime и все server/request параметры одинаковы.

## Recommendation

Для OpenCode/Hermes и интерактивной агентской работы на этом 16-GB стенде использовать **DFlash n4**. MTP n3 имеет смысл оставлять как fallback для случаев, где важнее наблюдаемая стабильность acceptance или требуется дальнейшая проверка качества на расширенном coding-наборе.

## Artifacts

- `scripts/a11_q3_mtp_n3_results.json`
- `scripts/a11_q3_dflash_n4_results.json`
- `scripts/a11_q3_mtp_n3_server.log`
- `scripts/a11_q3_dflash_n4_server.log`
- `scripts/a11_q3_mtp_vs_dflash.py` (исходный harness; его финальный агрегатор содержит bug при обходе `allr.items()` после добавления `methodology`)
