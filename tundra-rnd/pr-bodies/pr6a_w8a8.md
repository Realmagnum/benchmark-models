## Problem and result

Split out of #6 as an isolated single-change PR: remove `STRATA_PF_GEMM_W8A8=1` from the default `sm_89` (Ada Lovelace) table in `engine/src/core/nv_defaults.cpp`, keeping it opt-in (`STRATA_PF_GEMM_W8A8=1`) just like `sm_86` (`#10804`).

### Isolated answer to the previously observed prompt throughput drop (3,105 -> ~2,930 tok/s)

In the earlier mixed PR #6 run, disabling `STRATA_PF_GEMM_W8A8=1` was the sole cause of the prompt throughput drop. Isolated single-variable A-B-B-A on RTX 4060 Ti 16 GB confirms:
- **~5K agent prompts (`steps-agent.json`, A-B-B-A):** disabling `W8A8` lowers PP by **-3.89% to -5.17%** (`3151-3228 -> 3024-3094 tok/s`), while decode TG is neutral (`-0.51% to +1.35%`).
- **247K long-context retrieval (`retrieval-247k.json`):** PP `3096.5 -> 2919.4 tok/s` (**-5.72%**), TTFT `80.41s -> 85.20s`, TG `113.0 -> 116.4 tok/s` (`+3.01%`).
- **6-task deterministic reasoning (`steps-quality.json`):** both `W8A8=1` and `W8A8=0` scored **5/6** (`W8A8=0`: 1312 reasoning tokens / 10.3 s vs `W8A8=1`: 1377 reasoning tokens / 10.5 s).
- **Explicit override:** setting `STRATA_PF_GEMM_W8A8=1` explicitly restores the W8A8 prefill path; `sm_86` is untouched.

### Reconciling `nv_defaults_test.cpp` counts with #7 and sibling #6 split PRs

On base `0ffceb1fd`, removing `STRATA_PF_GEMM_W8A8` changes `sm_89` counts by `-1` (`26 + q4n` base; `t8`/`t12`: `27 + q4n`; `t16`: `26 + q4n`; `t20`: `27 + q4n`; `t24`/`t32`: `28 + q4n`). If merged with #7 (`+1` for `STRATA_RTX30_Q4_EXACT`) and the sibling `CPU_IQ_ALL_EXACT1` PR (`+1`), the combined base count reconciles to `27 + q4n + rtx30n` (verified on a local combined integration build passing all 4 CPU unit tests).

## Related issue

Addresses `CHANGES_REQUESTED` review on #6 (split `W8A8`, `CPU_IQ_ALL_EXACT1`, and `ADAPT_FETCH` into separate PRs; explain the prompt throughput delta with isolated measurements).

## Scope and cleanroom

- 2 files changed: `engine/src/core/nv_defaults.cpp`, `engine/src/core/nv_defaults_test.cpp` (+13/-4 lines, commit `f2928e3a6` on base `0ffceb1fd`).
- No `ggml` or `llama.cpp` code added; `sm_86` behavior completely untouched.

## Validation

Hardware / build manifest:
- GPU: NVIDIA GeForce RTX 4060 Ti 16 GB (`sm_89`, 34 SMs), driver `610.88`, Windows 11.
- Binary: baseline `0ffceb1fd` `strata.exe` (CUDA 12.8.93, `89-real`, `q4_lite`, `STRATA_WINDOW_MAX_T=16`), SHA-256 `ad49ada19d38da7539e0fcbbdd06d37336ccb0be0213d8e54376ca9809436fe9`, toggling only `STRATA_PF_GEMM_W8A8=0` (Candidate B) vs clean default `W8A8=1` (Baseline A).
- Model / command: `Swift-Qwen4-35B-A3B` IQ3_XXS (`prepared079`, `--resident-budget-gib 12 --kv int8 --prefill auto:8192 --vram-reserve-mib 1200 --max-context 262144 --spec 4 --mtp rt-q4_0 --mtp-q4 all --spec-min-p 0.35`), isolated `STRATA_DRAFT_COSTS_DIR`, same-day runs (2026-12-30).

| Workload | Baseline A (`W8A8=1`) PP | Candidate B (`W8A8=0`) PP | PP delta | Baseline A TG | Candidate B TG | TG delta | Notes |
|---|---:|---:|---:|---:|---:|---:|---|
| `code-edit` (A-B-B-A) | 3151.0 (3156.1, 3145.8) | 3028.3 (3026.4, 3030.1) | -3.89% | 326.5 (328.0, 324.9) | 327.4 (327.1, 327.7) | +0.29% | exact parity (`ec58f3a65e2f4c70`) |
| `json-write` (A-B-B-A) | 3189.4 (3189.7, 3189.1) | 3024.5 (2998.1, 3050.8) | -5.17% | 273.7 (275.1, 272.3) | 272.3 (272.4, 272.2) | -0.51% | `stop` all 4 runs |
| `diff-edit` (A-B-B-A) | 3228.0 (3226.8, 3229.1) | 3093.9 (3093.1, 3094.7) | -4.15% | 181.1 (182.6, 179.5) | 183.5 (183.2, 183.8) | +1.35% | `stop` all 4 runs |
| `retrieval-247k` (A/B) | 3096.5 | 2919.4 | -5.72% | 113.0 | 116.4 | +3.01% | TTFT 80.41s -> 85.20s |
| `steps-quality` (6 tasks) | — | — | — | — | — | — | 5/6 vs 5/6 (1377 vs 1312 rtok, 10.5s vs 10.3s) |

**Passed:**
- `nv_defaults_test.exe`, `adapt_fetch_default_test.exe`, `rtx30_switch_test.exe`, `rtx30_firstuse_test.exe` (covering 8/12/16/20/24/32 GiB `sm_89` and `sm_86` untouched): all `rc=0`.
- `tools/check_no_ggml.py --sources`, `downstream/gate/check_licenses.py`, `downstream/sync/modular_check.py`, `downstream/ci/validate.py`, `downstream/profiles/validate.py`: all `rc=0`.
- Combined integration merge with #7 and sibling #6 split PRs: all 4 CPU unit tests `rc=0`.

**Failed:**
- None.

**Not run:**
- Physical hardware runs on 8 GiB or 24 GiB Ada GPUs (only RTX 4060 Ti 16 GB is available locally; 8/12/16/20/24/32 GiB table counts are covered by unit tests).
- 128K multi-needle recall benchmark (the `sm_86` `#10804` regression that motivated keeping `W8A8` opt-in).

## Quality and parity

Disabling lossy W8A8 prefill moves `sm_89` back to the higher-precision prefill path matching `sm_86` (`#10804`), with identical `code-edit` output (`ec58f3a65e2f4c70`) and 5/6 on `steps-quality` (1312 vs 1377 reasoning tokens).
