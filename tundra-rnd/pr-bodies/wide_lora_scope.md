## [Engine] Keep shared expert LoRA error checking in scope

On `2c2b251d6`, CUDA 12.8.93, MSVC 19.44, Windows x64, `q4_lite`, modular CUDA `89-real` with `STRATA_WINDOW_MAX_T=16`, the build stops in `shared_expert.cu` at lines 2035, 2045 and 2057: `identifier "check_rt_lora" is undefined`.

Move the existing local lambda next to `rt_lora` under the same `TUNDRA_WITH_LORA` guard. The gate-input call sites can now see it. No change to the checks or kernel arithmetic.

Verified locally with the same build: `strata`, `mmvq_il_parity` link; `check_no_mmq.py` clean for both. `nv_defaults_test`, `adapt_fetch_default_test`, `rtx30_switch_test` and `rtx30_firstuse_test` pass. The `ampere-first` build passes SpillGate (128 CUDA objects, 9808 entries, 503 spills, 0 blocked; 15 upstream byte changes, 8 increases, all increases in `native_mmvq.cu`) and ModularSpillGate (11 CUDA objects, 168 entries, 0 violations). All 11 entries from `shared_expert.cu` are spill-free. Source provenance, licensing, modular layering, CI and profile checks pass.

Source history: `git bisect --no-checkout` between `0ffceb1fd` and `c45443fc4` identifies `2eec4b99e` as the first revision containing the affected `shared_expert.cu` blob. The file is identical in v0.3.0 and v0.3.1. This is a source comparison, not a build at each revision.

Not tested: inference with a LoRA adapter; physical Ampere GPU. The separate pre-existing IQ4_XS parity failure remains on this build. This patch is a compile fix only.
