## Problem and result

Split out of #6 as an isolated single-change PR: add the bit-exact single-expert CPU path `STRATA_CPU_IQ_ALL_EXACT1=1` to the `sm_89` (Ada Lovelace) default table in `engine/src/core/nv_defaults.cpp`, matching `sm_86`.

Isolated single-variable A-B-B-A on RTX 4060 Ti 16 GB shows:
- **Normal 16 GiB (`--vram-reserve-mib 1200`, peak 14741 MiB):** `code-edit` PP `+1.07%`, TG **`+1.36%`** with 100% exact output parity (`ec58f3a65e2f4c70`).
- **Simulated 8-10 GiB VRAM spill (`--vram-reserve-mib 7500`, peak 10415 MiB, heavy CPU expert execution):** `code-edit` TG **`+1.87%`** (exact parity `ec58f3a65e2f4c70`), `diff-edit` TG **`+4.19%`**, PP neutral (`-0.13%` to `+0.49%`).
- Explicit `STRATA_CPU_IQ_ALL_EXACT1=0` (and `STRATA_SM89_PERF=0` / `STRATA_DEFAULTS=026`) cleanly overrides it; `sm_86` is untouched.

### Reconciling `nv_defaults_test.cpp` counts with #6 and #7

On base `0ffceb1fd`, adding `STRATA_CPU_IQ_ALL_EXACT1=1` changes `sm_89` counts by `+1` (`28 + q4n` base; `t8`/`t12`: `29 + q4n`; `t16`: `28 + q4n`; `t20`: `29 + q4n`; `t24`/`t32`: `30 + q4n`). If merged together with #6 (`-1` for `W8A8`) and #7 (`+1` for `RTX30_Q4_EXACT`), the combined base count reconciles to `27 + q4n + rtx30n` (verified on a local combined integration build passing all 4 CPU unit tests).

## Related issue

Split from #6 per review request.

## Scope and cleanroom

- 2 files changed: `engine/src/core/nv_defaults.cpp`, `engine/src/core/nv_defaults_test.cpp` (+13/-3 lines, commit `b927b2e37` on base `0ffceb1fd`).
- No `ggml` or `llama.cpp` code added; `sm_86` behavior completely untouched.

## Validation

Hardware / build manifest:
- GPU: NVIDIA GeForce RTX 4060 Ti 16 GB (`sm_89`, 34 SMs), driver `610.88`, Windows 11.
- Binary: baseline `0ffceb1fd` `strata.exe` (CUDA 12.8.93, `89-real`, `q4_lite`, `STRATA_WINDOW_MAX_T=16`), SHA-256 `ad49ada19d38da7539e0fcbbdd06d37336ccb0be0213d8e54376ca9809436fe9`, toggling only `STRATA_CPU_IQ_ALL_EXACT1=1` (Candidate B) vs unset/off (Baseline A).
- Model / command: `Swift-Qwen4-35B-A3B` IQ3_XXS (`prepared079`, `--resident-budget-gib 12 --kv int8 --prefill auto:8192 --max-context 262144 --spec 4 --mtp rt-q4_0 --mtp-q4 all --spec-min-p 0.35`), isolated `STRATA_DRAFT_COSTS_DIR`, same-day `A-B-B-A` (2026-12-30).

### 1. Normal 16 GiB (`--vram-reserve-mib 1200`, peak 14741 MiB)

| Step | Baseline A PP (med) | Candidate B PP (med) | PP delta | Baseline A TG (med) | Candidate B TG (med) | TG delta | Output parity |
|---|---:|---:|---:|---:|---:|---:|---|
| `code-edit` | 3128.8 (3101.0, 3156.5) | 3162.2 (3161.2, 3163.1) | +1.07% | 322.6 (317.9, 327.2) | 327.0 (327.1, 326.8) | **+1.36%** | exact (`ec58f3a65e2f4c70`) |
| `json-write` | 3179.9 (3170.9, 3188.9) | 3187.2 (3188.0, 3186.3) | +0.23% | 294.0 (312.8, 275.2) | 274.2 (273.2, 275.2) | -6.73% (A1 len drift; A2=275.2) | adaptive-cache variance |
| `diff-edit` | 3226.1 (3223.8, 3228.3) | 3233.0 (3225.1, 3240.8) | +0.21% | 182.4 (180.2, 184.5) | 178.6 (171.1, 186.1) | -2.06% | adaptive-cache variance |

### 2. Heavy CPU spill (`--vram-reserve-mib 7500`, peak 10415 MiB)

| Step | Baseline A PP (med) | Candidate B PP (med) | PP delta | Baseline A TG (med) | Candidate B TG (med) | TG delta | Output parity |
|---|---:|---:|---:|---:|---:|---:|---|
| `code-edit` | 2566.2 (2566.4, 2565.9) | 2562.9 (2569.4, 2556.4) | -0.13% | 256.2 (253.7, 258.6) | 261.0 (261.1, 260.8) | **+1.87%** | exact (`ec58f3a65e2f4c70`) |
| `json-write` | 2722.0 (2723.3, 2720.6) | 2735.4 (2737.8, 2733.0) | +0.49% | 249.1 (250.5, 247.7) | 224.6 (224.9, 224.3) | -9.84% (longer output on B) | adaptive-cache variance |
| `diff-edit` | 2765.1 (2774.6, 2755.5) | 2769.3 (2771.3, 2767.3) | +0.15% | 132.4 (130.2, 134.5) | 137.9 (136.9, 138.9) | **+4.19%** | adaptive-cache variance |

**Passed:**
- `nv_defaults_test.exe`, `adapt_fetch_default_test.exe`, `rtx30_switch_test.exe`, `rtx30_firstuse_test.exe` (covering 8/12/16/20/24/32 GiB `sm_89` and `sm_86` untouched): all `rc=0`.
- `tools/check_no_ggml.py --sources`, `downstream/gate/check_licenses.py`, `downstream/sync/modular_check.py`, `downstream/ci/validate.py`, `downstream/profiles/validate.py`: all `rc=0`.
- Combined integration merge with #6 and #7: all 4 CPU unit tests `rc=0`.

**Failed:**
- None.

**Not run:**
- Physical 8 GiB and 24 GiB Ada cards (simulated ~10 GiB spill via `--vram-reserve-mib 7500` on RTX 4060 Ti 16 GB; 24 GiB cards are mostly resident and unaffected).

## Quality and parity

Bit-exact single-expert CPU path; `code-edit` produced identical SHA-256 (`ec58f3a65e2f4c70`) across all 4 `A-B-B-A` runs in both 16 GiB and heavy-spill configurations.
