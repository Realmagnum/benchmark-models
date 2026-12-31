## Problem and result

Split out of #8 as a **Draft** PR covering only `engine/src/kernels/cuda/native_mmvq.cu` (+23/-5 lines on base `0ffceb1fd`, commit `63f88e215`):
1. Generalize `ad102_b6_on()` from AD102-only (`sms == 114 && bus == 384 && l2 >= 72 MiB`) to Ada GPUs with `>= 30 MiB` L2 cache (`p.major == 8 && p.minor == 9 && p.l2CacheSize >= (30 << 20)`), covering AD106 (RTX 4060 Ti, 32 MiB L2) and larger Ada parts.
2. Add AD106/AD107 (`sm_89`, `sms <= 36`) interleaved MMVQ row tables (`kIlRows_89_ad106`, `kIlRows58_89_ad106`) under isolated arch key `890`, keeping `kIlRows_89` / `kIlRows58_89` (RTX 4070 / 4080 / 4090) and `sm_86` untouched.
3. Respect `il_89_opt_in()` for `cc == 890` (`STRATA_MMVQ_IL_89=0` and `STRATA_DEFAULTS=026` both cleanly fall back to `kIlRowsShared`).

### Root cause of the previously reported `IQ4_XS` bit mismatch

Comparing `mmvq_il_parity.exe` on baseline `0ffceb1fd` vs candidate `63f88e215` with identical clean-env inputs on RTX 4060 Ti produces **byte-for-byte identical output** (148 identical `IQ4_XS` `FAIL` lines across `T=2..8`, `rows=1/2/4` and `rows=0` for `T>=3`). The mismatch **100% predates this PR**:
- Reference `IQ4XSTraits` (`native_mmvq.cu` lines 1201-1215) computes `r.d = __half2float(w->d) * (r.ls - 32); d = r.d * d8; return d * sumi;` (multiplying `ls - 32` into FP32 scale `d` before multiplying `sumi`).
- Interleaved `IlIQ4XS` (`native_mmvq.cu` lines 2934-2936, matching scalar `iq4_xs_q8_dot`) computes `sumi *= (r.ls - 32); d = r.dw * d8[c]; out[c] = d * sumi;` (integer multiply before FP32 cast and different FP32 association).
- `kIlRows_89_ad106` / `kIlRows58_89_ad106` keep the `IQ4_XS` rows identical to `kIlRows_89` / `kIlRows58_89`. All other types (`Q4_K`, `Q5_K`, `Q6_K`, `Q3_K`) pass `mmvq_il_parity.exe` bitwise (`rc=0`).

### Why this PR is Draft

End-to-end A-B-B-A on `Swift-Qwen4-35B-A3B` (`IQ3_XXS`, MTP4) on RTX 4060 Ti 16 GB is performance-neutral within run-to-run variance (routed `IQ3_XXS` experts dominate decode rather than dense K-quant MMVQ). Keeping this Draft until end-to-end K-quant (`UD-Q4_K_XL`) gains on AD106 and non-regression on AD104/AD103 (4070/4080) are verified.

## Related issue

Split from #8 per review request.

## Scope and cleanroom

- Single file changed: `engine/src/kernels/cuda/native_mmvq.cu` (+23/-5 lines, commit `63f88e215` on base `0ffceb1fd`).
- No `ggml` or `llama.cpp` code added; `sm_86` and non-AD106 `sm_89` tables untouched.

## Validation

Hardware / build manifest:
- GPU: NVIDIA GeForce RTX 4060 Ti 16 GB (`sm_89`, 34 SMs, 32 MiB L2), driver `610.88`, Windows 11.
- Toolchain: VS 2022 Community (MSVC 19.44.35226.0), CUDA 12.8.93 (`89-real`, `STRATA_GEOMETRY=q4_lite`, `STRATA_WINDOW_MAX_T=16`, `STRATA_Q6K_EXPERTS=ON`).
- Baseline A (`0ffceb1fd`): `strata.exe` SHA-256 `ad49ada19d38da7539e0fcbbdd06d37336ccb0be0213d8e54376ca9809436fe9`.
- Candidate B (`63f88e215`): `strata.exe` SHA-256 `50c6a171e89d595bd10677f02b69406269e6412facb02ae8fa67cb57016ec1a7`.
- Model / command: `Swift-Qwen4-35B-A3B` IQ3_XXS (`prepared079`, `--resident-budget-gib 12 --kv int8 --prefill auto:8192 --vram-reserve-mib 1200 --max-context 262144 --spec 4 --mtp rt-q4_0 --mtp-q4 all --spec-min-p 0.35`), clean env, isolated `STRATA_DRAFT_COSTS_DIR` per run, same-day `A-B-B-A` (2026-12-30).

| Step | Baseline A PP (med) | Candidate B PP (med) | PP delta | Baseline A TG (med) | Candidate B TG (med) | TG delta | Output parity |
|---|---:|---:|---:|---:|---:|---:|---|
| `code-edit` | 3140.7 (3132.5, 3148.8) | 3103.2 (3128.2, 3078.1) | -1.19% | 325.8 (327.9, 323.7) | 325.6 (325.8, 325.3) | -0.08% | exact (`ec58f3a65e2f4c70`) |
| `json-write` | 3168.6 (3174.2, 3163.0) | 3163.7 (3154.0, 3173.4) | -0.15% | 294.2 (274.2, 314.2) | 295.4 (273.7, 317.1) | +0.41% | matched pair of shas |
| `diff-edit` | 3216.4 (3219.3, 3213.5) | 3209.4 (3227.8, 3190.9) | -0.22% | 181.1 (182.0, 180.1) | 179.2 (176.3, 182.1) | -1.02% | adaptive-cache variance |

Cold load: A `29.87s / 28.76s` vs B `29.80s / 28.29s`; peak VRAM: A `14741 MiB` vs B `14745 / 14741 MiB`.

**Passed:**
- `mmvq_il_parity.exe` (`MMVQ_IL_ONLY=Q4_K|Q5_K|Q6_K|Q3_K`): `rc=0` bitwise OK (clean env, `STRATA_MMVQ_IL_89=0`, and `STRATA_DEFAULTS=026`).
- `python tools/check_no_mmq.py`: `bytes CLEAN; cuobjdump (4939 device functions) CLEAN`.
- `tools/check_no_ggml.py --sources`, `downstream/gate/check_licenses.py`, `downstream/sync/modular_check.py`, `downstream/ci/validate.py`, `downstream/profiles/validate.py`: all `rc=0`.

**Failed:**
- `mmvq_il_parity.exe` unfiltered `IQ4_XS`: 148 `FAIL` lines — proven identical to baseline `0ffceb1fd` (pre-existing FP32 association difference between `IQ4XSTraits` and `IlIQ4XS`).

**Not run:**
- End-to-end K-quant (`UD-Q4_K_XL`) A-B-B-A on RTX 4060 Ti.
- Hardware verification on RTX 4070 / 4080 / 4090 or `sm_86`.

## Quality and parity

Bitwise identical to baseline across all `Q4_K`, `Q5_K`, `Q6_K`, and `Q3_K` cases in `mmvq_il_parity.exe`; `code-edit` greedy output SHA-256 is 100% identical across all 4 `A-B-B-A` runs (`ec58f3a65e2f4c70`).
