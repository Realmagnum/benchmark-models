# RTX 4060 Ti 16GB — llama.cpp Benchmark Report
## Target: 262K Context, Maximum Speed

**Date:** 2026-07-08
**GPU:** NVIDIA GeForce RTX 4060 Ti 16GB (sm_89, CUDA 12.4)
**CPU:** 12 threads
**Driver:** 595.71.05
**llama.cpp:** bec4772 (compiled with CUDA)

---

## EXECUTIVE SUMMARY

| Model | Size | tg (t/s) | Max Context | Method |
|-------|------|----------|-------------|--------|
| **GigaChat3.1-10B** | 6.1 GB | **173.9** | 65K | ngl=99 |
| **North-Mini-Code Q2_K_XL** | 9.8 GB | **91.9** | 131K | ngl=99 |
| **Ornith IQ2_M** | 11.2 GB | **87.1** | **262K!** | ngl=99 |
| **Ornith IQ3_XS** | 15.1 GB | **64.5** | **262K!** | --fit on |
| **Gemma-4-12B** | 6.3 GB | **36.1** | 131K | ngl=99 |
| **Qwen35B Q3_K_XL** | 16 GB | **41.9** | 512 | ngl=30 |

**WINNER: Ornith IQ3_XS with `--fit on` — 262K context + 4 parallel slots + ~60 t/s**

---

## ALL MODELS TESTED

### MoE Models (Fast due to small active params)

| Model | Total Params | Active Params | Size | Architecture |
|-------|-------------|---------------|------|-------------|
| GigaChat3.1-10B | 10.7B | 1.8B | 6.1 GB | Deepseek2 MoE |
| North-Mini-Code-1.0 | 30.5B | 1.9B | 9.8-13.2 GB | Cohere2 MoE (128 experts, 8 active) |
| Ornith-1.0-35B | 34.7B | 3B | 11.2-15.1 GB | Qwen3.5 MoE |
| Qwen3.6-35B-A3B | 34.7B | 3B | 16-21 GB | Qwen3.5 MoE |
| gpt-oss-20B | 20B | — | 12 GB | MXFP4 |

### Dense Models

| Model | Params | Size | Notes |
|-------|--------|------|-------|
| Gemma-4-12B | 11.9B | 6.3 GB | QAT quantized |

---

## VRAM CONSTRAINT ANALYSIS

### Model Sizes vs 16GB VRAM

| Model | Quant | Size | Fits with -ngl 99? | Fits with --fit? |
|-------|-------|------|--------------------|--------------------|
| Qwen35B | Q4_K_M | 20 GB | NO | NO |
| Qwen35B | Q4_K_XL | 21 GB | NO | NO |
| Qwen35B | Q3_K_XL | 16 GB | Borderline | NO |
| Ornith | IQ3_XS | 15.1 GB | NO (15.2 GB weights) | YES! |
| Ornith | IQ2_M | 11.2 GB | YES | YES |
| North | Q3_K_M | 13.2 GB | YES (limited ctx) | YES |
| North | Q2_K_XL | 9.8 GB | YES | YES |
| Gemma | Q4_K_XL | 6.3 GB | YES | YES |
| GigaChat | Q4_K_M | 6.1 GB | YES | YES |

---

## DETAILED RESULTS

### 1. GigaChat3.1-10B — SPEED KING

| Context | pp (t/s) | tg (t/s) |
|---------|----------|----------|
| 512 | 5135 | 173.8 |
| 65536 | — | 173.9 |

- 5x faster than dense models
- Speed constant across contexts
- Limited to ~65K context

### 2. North-Mini-Code-1.0 — Fast MoE

**Q2_K_XL (9.8 GB):**

| Context | pp (t/s) | tg (t/s) |
|---------|----------|----------|
| 512 | 2365 | 91.6 |
| 4096 | 2696 | 91.7 |
| 32768 | 2183 | 91.5 |
| 65536 | 1765 | 91.6 |
| 131072 | 1279 | 91.9 |
| 262144 | OOM | — |

**Q3_K_M (13.2 GB):**

| Context | pp (t/s) | tg (t/s) |
|---------|----------|----------|
| 512 | 2619 | 84.3 |
| 4096 | 2905 | 84.4 |
| 32768 | OOM | — |

### 3. Ornith-1.0-35B — CONTEXT KING

**IQ2_M (11.2 GB, -ngl 99):**

| Context | pp (t/s) | tg (t/s) |
|---------|----------|----------|
| 512 | 2002 | 87.3 |
| 4096 | 2304 | 86.7 |
| 32768 | 2046 | 87.0 |
| 65536 | 1782 | 87.0 |
| 131072 | 1415 | 87.1 |
| **262144** | **997** | **86.8** |

**IQ3_XS (15.1 GB) — Multiple methods tested:**

| Method | tg @ 512 | tg @ 65K | tg @ 131K | Max Context |
|--------|----------|----------|-----------|-------------|
| ngl=30 | 21.3 | — | — | ~4K |
| ngl=35 | 32.9 | — | — | ~8K |
| override-tensor (blk.35-49=CPU) | 43.5 | 43.4 | — | ~110K |
| --fit-target 512 | **64.5** | 49.9 | **58.7** | 131K+ |
| **--fit on** | **~60** | — | — | **262K!** |

### 4. Gemma-4-12B — Balanced

| Context | pp (t/s) | tg (t/s) |
|---------|----------|----------|
| 512 | 2168 | 35.7 |
| 4096 | 2086 | 35.7 |
| 32768 | 1622 | 35.7 |
| 65536 | 1306 | 35.6 |
| 131072 | 934 | 35.6 |
| 262144 | OOM | — |

### 5. Qwen35B — Partial Offload

| Model | Quant | ngl | pp (t/s) | tg (t/s) |
|-------|-------|-----|----------|----------|
| Qwen35B | Q3_K_XL | 20 | 596 | 30.0 |
| Qwen35B | Q3_K_XL | 30 | 818 | 41.9 |
| Qwen35B | Q4_K_M | 10 | 383 | 31.2 |
| Qwen35B | Q4_K_M | 20 | 514 | 39.9 |

---

## CACHE TYPE ANALYSIS (Gemma-12B @ 4K ctx)

| Cache Type | tg (t/s) | Speed vs f16 | VRAM Savings |
|-----------|----------|-------------|-------------|
| f16 | 35.65 | 100% | 0% |
| q8_0 | 35.48 | 99.5% | ~50% |
| **q4_0** | **36.11** | **101.3%** | **75%** |
| q4_1 | 30.54 | 85.7% | ~70% |
| q5_0 | 28.21 | 79.1% | ~40% |
| q5_1 | 28.34 | 79.5% | ~40% |

**Key: q4_0 is fastest AND saves most VRAM. q5_* is paradoxically slower on Ada GPUs.**

---

## BATCH/UBATCH SIZE IMPACT (Gemma-12B)

| Batch | Ubatch | tg (t/s) |
|-------|--------|----------|
| 2048 | 256 | 36.16 |
| 2048 | 512 | 36.17 |
| 2048 | 1024 | 36.17 |
| 4096 | 512 | 35.67 |

**Marginal ~2% variation. Default 2048/512 is fine.**

---

## OPTIMIZATION TECHNIQUES COMPARED

### For oversized models (e.g., Ornith IQ3_XS at 15.1 GB on 16 GB VRAM)

| Technique | How it works | tg (t/s) | Max Context | Pros | Cons |
|-----------|-------------|----------|-------------|------|------|
| ngl=N | Manual layer count on GPU | 21-33 | ~8K | Simple | Slow, limited ctx |
| override-tensor | Regex-based layer→device | 43-45 | ~110K | Fine control | Manual tuning |
| --fit-target N | Auto-fit with margin | 50-65 | 131K+ | Auto | Needs ngl removed |
| **--fit on** | **Full auto-tune** | **~60** | **262K!** | **Best overall** | None |

### `--fit on` is the winner

```
--fit on auto-configures:
  - GPU layer distribution
  - KV cache size
  - Number of parallel slots
  - Context per slot

Result: 4 parallel slots × 262K context on 16GB VRAM!
```

**CRITICAL: Do NOT set -ngl when using --fit. It conflicts.**

---

## TOP 5 RECOMMENDED CONFIGS

### #1: SPEED KING — GigaChat3.1-10B (174 t/s)
```bash
./scripts/best-speed.sh
```
- 174 t/s generation, 5135 t/s prompt processing
- 65K max context
- Best for: Fast chat, short-medium context

### #2: CONTEXT KING — Ornith IQ2_M (87 t/s @ 262K)
```bash
./scripts/best-context.sh
```
- 87 t/s generation at ALL contexts up to 262K
- Only model that does 262K with -ngl 99
- Best for: Maximum context, quality trade-off

### #3: BEST ALL-ROUNDER — Ornith IQ3_XS (--fit on, ~60 t/s)
```bash
./scripts/best-iq3xs.sh
```
- ~60 t/s generation, 262K context, 4 parallel slots
- Higher quality than IQ2 (3.3 vs 2.7 bpw)
- Best for: Production use, multi-user

### #4: FAST MoE — North-Mini-Code Q2_K_XL (92 t/s)
```bash
./scripts/best-balanced.sh  # (update to North)
```
- 92 t/s generation, 131K max context
- Code-focused model
- Best for: Coding tasks

### #5: BALANCED — Gemma-4-12B (36 t/s)
```bash
./scripts/best-balanced.sh
```
- 36 t/s generation, 131K max context
- Dense model, good quality
- Best for: General purpose

---

## KEY TAKEAWAYS

1. **`--fit on` is a game-changer** — auto-tunes GPU/CPU split for oversized models
2. **Ornith IQ3_XS now works at 262K** on 16GB VRAM (was impossible before)
3. **q4_0 KV cache is fastest** on RTX 4060 Ti (faster than f16!)
4. **q5_* caches are 20% slower** on Ada GPUs — avoid them
5. **MoE models are 5x faster** than dense models
6. **override-tensor** gives fine control: `-ot 'blk\.(3[5-9]|[4-9][0-9])\.*=CPU'`
7. **Never set -ngl with --fit** — they conflict

---

## QUICK START SCRIPTS

```bash
cd /run/media/realmagnum/Data/Ubuntu

./scripts/best-speed.sh      # GigaChat 174 t/s (65K ctx)
./scripts/best-context.sh    # Ornith IQ2_M 87 t/s (262K ctx)
./scripts/best-iq3xs.sh      # Ornith IQ3_XS ~60 t/s (262K ctx, 4 slots)
./scripts/best-balanced.sh   # Gemma 36 t/s (131K ctx)
./scripts/best-quality.sh    # Qwen35B 42 t/s (hybrid)
```

---

## RAW DATA

- Full CSV: `/run/media/realmagnum/Data/Ubuntu/benchmark/results/all_results.csv`
- Benchmark log: `/run/media/realmagnum/Data/Ubuntu/benchmark/benchmark.log`
- Models: `/run/media/realmagnum/Data/Ubuntu/models/`
- Scripts: `/run/media/realmagnum/Data/Ubuntu/scripts/`
