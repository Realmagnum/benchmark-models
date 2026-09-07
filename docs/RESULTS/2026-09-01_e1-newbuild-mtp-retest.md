# E1: Новый билд llama.cpp HEAD (03:47 build-cu12-e1) — A/B и MTP retest

> Дата: 2026-09-01 05:06
> Конфиг теста: q4_0 KV, 4096 ctx, -ngl 999, locked 2800, thinking off, prompt_n ≈720 ток, pred_n=200, 3 прогона (retest) / 5 прогонов (fair A/B).
> Новый билд: `src-llama/llama.cpp/build-cu12-e1/bin/llama-server.exe` (HEAD после 50f068f).
> Старый билд: `src-llama/llama.cpp/build-cu12/bin/llama-server.exe` (50f068f).

## Fair A/B (e1_fair_ab.py, 5 runs)

| build | PP mean (t/s) | TG mean (t/s) |
|---|---|---|
| old 50f068f | 39.14 ±0.26 | 37.18 ±0.02 |
| new E1 HEAD | 39.39 ±0.26 | 37.54 ±0.05 |
| Δ | +0.6% | +1.0% |

Вердикт: разница <1%, в пределах B17-шума. **Нет причин менять baseline** — остаёмся на 50f068f.

## MTP n-max retest на новом билде (e1_mtp_retest_results.jsonl)

| n-max | PP mean (t/s) | TG mean (t/s) |
|---|---|---|
| 2 | 35.46 ±0.27 | 33.45 ±0.01 |
| 3 | 42.30 ±0.22 | 33.97 ±0.03 |
| 4 | 43.39 ±0.66 | 27.17 ±0.18 |

- n-max 3 даёт лучший TG (33.97) при высокой PP (42.3).
- n-max 4 падает по TG на ~20% (27.2) — draft-ов слишком много, overhead на выбор/верификацию.
- n-max 2 уступает n-max 3 по PP на ~16%.

**E1 ЗАКРЫТ**: baseline остаётся 50f068f + MTP n3. Новый билд HEAD пригоден для пересборки при появлении релевантных фич (CUDA MoE fusion, flash-attn XOR-swizzle), но для текущего стека преимущества не доказаны.

## Грабли

- №23: `restart_baseline_newbuild.py` в фоне через Hermes terminal(timeout) → при timeout'е тушится и llama-server. Решение: `background=true` без notify, управлять через `process(action=poll)`.
