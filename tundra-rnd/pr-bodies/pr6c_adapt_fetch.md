## Problem and result

Split out of #6 as a **Draft** PR: extend `adapt_fetch_default_card()` in `engine/src/core/nv_defaults.cpp` for `sm_89` (Ada Lovelace) from `kAdaptFetchLowVramBytes` (13 GiB) to `kAdaptFetchMaxVramBytes` (16 GiB), while keeping `sm_86` unchanged at `<= 13 GiB`.

### Why this PR is Draft (and recommendation to keep opt-in)

Isolated single-variable A-B-B-A on RTX 4060 Ti 16 GB (`STRATA_ADAPT_FETCH=2` vs unset/off on `0ffceb1fd`) did **not** show a clean win justifying a default change:
- `code-edit`: PP `-0.13%`, TG `+0.20%`, exact output parity (`ec58f3a65e2f4c70`).
- `diff-edit`: PP `-0.21%`, TG **`-1.92%`** (`184.55 -> 181.00 tok/s`).
- `json-write`: PP `-0.01%`, TG `+6.34%`, **but** Candidate B run 2 hit `finish_reason=length` (8192-token generation limit), whereas both Baseline A runs finished cleanly with `finish_reason=stop` and identical SHA-256 (`8ce06ac9769f564c`).
- Per `CONTRIBUTING.md` ("keep opt-in defaults until evidence justifies changing"), keeping `STRATA_ADAPT_FETCH=2` opt-in at 16 GiB on `sm_89` (and closing or holding this Draft unless multi-card 16 GiB evidence justifies it) is the safer default.

## Related issue

Split from #6 per review request.

## Scope and cleanroom

- 3 files changed: `engine/src/core/nv_defaults.cpp`, `engine/src/core/nv_defaults_test.cpp`, `engine/src/core/adapt_fetch_default_test.cpp` (+11/-3 lines, commit `c3b4c2697` on base `0ffceb1fd`).
- No `ggml` or `llama.cpp` code added; `sm_86` (`<= 13 GiB`) completely untouched.

## Validation

Hardware / build manifest:
- GPU: NVIDIA GeForce RTX 4060 Ti 16 GB (`sm_89`, 34 SMs), driver `610.88`, Windows 11.
- Binary: baseline `0ffceb1fd` `strata.exe` (CUDA 12.8.93, `89-real`, `q4_lite`, `STRATA_WINDOW_MAX_T=16`), SHA-256 `ad49ada19d38da7539e0fcbbdd06d37336ccb0be0213d8e54376ca9809436fe9`, toggling only `STRATA_ADAPT_FETCH=2` (Candidate B) vs unset/off (Baseline A).
- Model / command: `Swift-Qwen4-35B-A3B` IQ3_XXS (`prepared079`, `--resident-budget-gib 12 --kv int8 --prefill auto:8192 --vram-reserve-mib 1200 --max-context 262144 --spec 4 --mtp rt-q4_0 --mtp-q4 all --spec-min-p 0.35`), isolated `STRATA_DRAFT_COSTS_DIR`, same-day `A-B-B-A` (2026-12-30).

| Step | Baseline A PP (med) | Candidate B PP (med) | PP delta | Baseline A TG (med) | Candidate B TG (med) | TG delta | Finishes (A / B) |
|---|---:|---:|---:|---:|---:|---:|---|
| `code-edit` | 3162.8 (3169.1, 3156.5) | 3158.8 (3166.9, 3150.7) | -0.13% | 326.4 (326.9, 325.9) | 327.1 (327.2, 326.9) | +0.20% | `stop, stop` / `stop, stop` |
| `json-write` | 3177.4 (3184.2, 3170.5) | 3177.2 (3184.9, 3169.4) | -0.01% | 273.5 (275.1, 271.9) | 290.9 (275.7, 306.0) | +6.34% | `stop, stop` / `stop, length` |
| `diff-edit` | 3226.3 (3216.5, 3236.0) | 3219.4 (3221.4, 3217.4) | -0.21% | 184.6 (185.1, 184.0) | 181.0 (183.1, 178.9) | -1.92% | `stop, stop` / `stop, stop` |

Cold load: A `28.32s / 28.24s` vs B `28.31s / 28.24s`; peak VRAM: `14741 MiB` on all 4 runs.

**Passed:**
- `nv_defaults_test.exe`, `adapt_fetch_default_test.exe`, `rtx30_switch_test.exe`, `rtx30_firstuse_test.exe` (covering 8/12/16/20/24/32 GiB `sm_89` and `sm_86` untouched at `<= 13 GiB`): all `rc=0`.
- `tools/check_no_ggml.py --sources`, `downstream/gate/check_licenses.py`, `downstream/sync/modular_check.py`, `downstream/ci/validate.py`, `downstream/profiles/validate.py`: all `rc=0`.

**Failed:**
- `json-write` run 2 under `STRATA_ADAPT_FETCH=2` hit `finish_reason=length` (non-exact residency shift).

**Not run:**
- Physical 8 GiB, 24 GiB, or RTX 4080 16 GB hardware runs.

## Quality and parity

Non-exact (`STRATA_ADAPT_FETCH=2` changes expert residency timing); `code-edit` matched (`ec58f3a65e2f4c70`), while `json-write` diverged and hit `finish_reason=length` on run 2.
