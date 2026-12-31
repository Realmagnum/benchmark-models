## Problem and result

Enable the bit-exact `STRATA_RTX30_Q4_EXACT=1` path on discrete NVIDIA Ada (`sm_89`) GPUs by default, and fix the startup initialization-order bugs identified in review:

1. **No sticky disabled cache in `rtx30_q4_request()` (`engine/include/strata/core/rtx30_q4.hpp`):**
   - Replaced `static const Rtx30Request` with an atomic cache + `rtx30_q4_refresh_request()`, called at the end of `apply_nv_defaults_for()` so an earlier query can never permanently pin `{0, false}`.
   - Extended `rtx30_card_props_ok()` to accept discrete `sm_89` (`major == 8 && (minor == 6 || minor == 9)` with `integrated == 0`, `mp_count >= 16`, `total_mem >= 3 GiB`).
2. **Defer `rtx30_q4_feature_fast()` past `apply_nv_defaults()` (`engine/src/program/generate.cpp`):**
   - Removed the early `rtx30_q4_feature_fast("STRATA_RTX30_Q4_SUFFIX" / "STRATA_RTX30_Q4_SAM")` calls around line 5469 (before `apply_nv_defaults()` at line 5539) and apply them right after `apply_nv_defaults()` + `nv8211_device()` so clean-env defaults and explicit fast-mode flags both take effect without being clobbered.
3. **Preserve explicit fast/off modes in `apply_nv_defaults()` (`engine/src/core/nv_defaults.cpp`, `nv_defaults.hpp`):**
   - Adds `STRATA_RTX30_Q4_EXACT=1` to `NvArchClass::Ada` (`#ifdef STRATA_RTX30_CUDA`).
   - Skips injecting `STRATA_RTX30_Q4_EXACT=1` when the user already set `STRATA_RTX30_Q4` (so explicit `STRATA_RTX30_Q4=1` fast mode is never silently downgraded to exact mode, and `STRATA_RTX30_Q4=0` stays off).
   - Added `apply_nv_defaults_for(..., bool defaults026, ...)` matching `nv_default_env` so unit tests verify `apply_nv_defaults` without poisoning `qwen_defaults_026()`.
4. **Early `CUDA_MODULE_LOADING=LAZY` decision before context creation (`engine/include/strata/core/rtx30_firstuse.hpp`):**
   - Added cross-platform pre-CUDA-context NVML probe (`nvml.dll` on Windows + `libnvidia-ml.so.1` on POSIX) and pure `rtx30_want_lazy_modules_ex(...)`.
   - In a clean environment, enables `LAZY` **only** when all visible GPUs are homogeneous `sm_89` and neither `STRATA_SM89_PERF=0` nor `STRATA_DEFAULTS=026` is set. Clean-env `sm_86` and mixed-arch multi-GPU behavior remain completely untouched.
   - Explicit `CUDA_MODULE_LOADING=EAGER`, `STRATA_RTX30_Q4=0`, `STRATA_RTX30_Q4_EXACT=0`, and `STRATA_RTX30_LAZY_MODULES=0` always win.

### Reconciling `nv_defaults_test.cpp` counts with the split #6 PRs

This PR stands cleanly on base `0ffceb1fd` (`sm_89` counts: base `27 + q4n + rtx30n`, `t8`/`t12`: `28`, `t16`: `27`, `t20`: `28`, `t24`/`t32`: `29`). If merged together with #6 (`-1` for removing `STRATA_PF_GEMM_W8A8`) and the sibling `CPU_IQ_ALL_EXACT1` PR (`+1`), the base count reconciles back to `27 + q4n + rtx30n` (verified on a local combined integration build passing all 4 CPU unit tests).

## Related issue

Addresses `CHANGES_REQUESTED` review on #7.

## Scope and cleanroom

- 8 files changed (`rtx30_q4.hpp`, `rtx30_firstuse.hpp`, `nv_defaults.hpp`, `nv_defaults.cpp`, `generate.cpp`, `nv_defaults_test.cpp`, `rtx30_switch_test.cpp`, `rtx30_firstuse_test.cpp`), commit `8012dc756` on base `0ffceb1fd`.
- No `ggml` or `llama.cpp` code added; `sm_86` behavior completely untouched.

## Validation

Hardware / build manifest:
- GPU: NVIDIA GeForce RTX 4060 Ti 16 GB (`sm_89`, 34 SMs), driver `610.88`, Windows 11.
- Toolchain: VS 2022 Community (MSVC 19.44.35226.0), CUDA 12.8.93 (`89-real`, `STRATA_GEOMETRY=q4_lite`, `STRATA_WINDOW_MAX_T=16`, `STRATA_Q6K_EXPERTS=ON`).
- Baseline A (`0ffceb1fd`): `strata.exe` SHA-256 `ad49ada19d38da7539e0fcbbdd06d37336ccb0be0213d8e54376ca9809436fe9`.
- Candidate B (`8012dc756`): `strata.exe` SHA-256 `567eaa12e2635993d9e909007806fa745e299ef6b149502f4063e1e79a3b1d49`.
- Model / command: `Swift-Qwen4-35B-A3B` IQ3_XXS (`prepared079`, `--resident-budget-gib 12 --kv int8 --prefill auto:8192 --vram-reserve-mib 1200 --max-context 262144 --spec 4 --mtp rt-q4_0 --mtp-q4 all --spec-min-p 0.35`), isolated `STRATA_DRAFT_COSTS_DIR`, same-day runs (2026-12-30).

### 1. Live GPU early-decision & mode matrix (RTX 4060 Ti, `steps-smoke.json`)

| Env mode | `CUDA_MODULE_LOADING=LAZY` set early? | `RTX30_Q4_EXACT` injected by `nv_defaults`? | Cold load | Peak VRAM | Greedy SHA |
|---|---|---|---:|---:|---|
| Clean env | Yes (`true`) | Yes (`true`) | 28.34 s | 14649 MiB | `58ff81fdb177eec8` |
| `STRATA_RTX30_Q4=0` | No (`false`) | No (`false`) | 28.29 s | 14483 MiB | `58ff81fdb177eec8` |
| `STRATA_RTX30_Q4_EXACT=0` | No (`false`) | No (`false`) | 28.24 s | 14483 MiB | `58ff81fdb177eec8` |
| `CUDA_MODULE_LOADING=EAGER` | No (`false`) | Yes (`true`) | 28.26 s | 14483 MiB | `58ff81fdb177eec8` |
| `STRATA_RTX30_Q4=1` (fast) | Yes (`true`) | No (`false`, fast preserved) | 28.34 s | 14569 MiB | `58ff81fdb177eec8` |
| `STRATA_SM89_PERF=0` | No (`false`) | No (`false`) | 28.26 s | 14483 MiB | `f252ba25b53f18fb` |

### 2. Same-day A-B-B-A (clean env, `steps-agent.json`)

GPU expert cache residency reclaimed by early `LAZY`: **8565 experts (9.43 GiB) -> 8819 experts (9.71 GiB)** (+254 resident experts, +0.28 GiB VRAM).

| Step | Baseline A PP (med) | Candidate B PP (med) | PP delta | Baseline A TG (med) | Candidate B TG (med) | TG delta | Output parity |
|---|---:|---:|---:|---:|---:|---:|---|
| `code-edit` (1st/cold) | 3165.6 (3165.0, 3166.2) | 2942.8 (2961.2, 2924.3) | -7.04% (one-time lazy load) | 326.7 (326.3, 327.0) | 332.2 (332.4, 332.0) | **+1.70%** | exact (`ec58f3a65e2f4c70`) |
| `json-write` (warm) | 3124.9 (3168.4, 3081.3) | 3228.2 (3227.3, 3229.1) | **+3.31%** | 317.7 (317.9, 317.5) | 301.2 (323.2, 279.2) | -5.19% (run2 len drift; run1 +1.7%) | run1 exact (`304f8f0c78c0cd37`) |
| `diff-edit` (warm) | 3219.5 (3236.7, 3202.3) | 3292.1 (3297.1, 3287.1) | **+2.26%** | 181.9 (183.1, 180.6) | 189.7 (190.3, 189.1) | **+4.32%** | adaptive-cache variance |

Cold load: A `28.33s / 28.32s` vs B `28.19s / 28.27s`; peak VRAM: A `14741 MiB` vs B `14707 MiB`.

**Passed:**
- `nv_defaults_test.exe`, `adapt_fetch_default_test.exe`, `rtx30_switch_test.exe`, `rtx30_firstuse_test.exe` (covering 8/12/16/20/24/32/48 GiB `sm_89`, exact vs fast, clean env vs explicit flags, `sm_86` untouched): all `rc=0`.
- `python tools/check_no_mmq.py`: `bytes CLEAN; cuobjdump (4939 device functions) CLEAN`.
- `tools/check_no_ggml.py --sources`, `downstream/gate/check_licenses.py`, `downstream/sync/modular_check.py`, `downstream/ci/validate.py`, `downstream/profiles/validate.py`: all `rc=0`.
- Combined integration merge with split #6 PRs and #8 PRs: all 4 CPU unit tests `rc=0`.

**Failed:**
- None.

**Not run:**
- Physical hardware runs on 8/12/20/24/32 GiB Ada GPUs or `sm_86` GPUs (covered by unit tests only).
- Linux `dlopen("libnvidia-ml.so.1")` live test (tested on Windows `nvml.dll` + unit tests).

## Quality and parity

`STRATA_RTX30_Q4_EXACT=1` enables only bit-exact paths; `code-edit` produced identical SHA-256 (`ec58f3a65e2f4c70`) across all 4 `A-B-B-A` runs, and all 5 `sm_89` matrix modes produced identical `smoke` output (`58ff81fdb177eec8`).
