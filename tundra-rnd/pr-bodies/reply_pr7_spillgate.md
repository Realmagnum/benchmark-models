Added `ampere-first` (`86-real`) `SpillGate` + `ModularSpillGate` verification on Windows 11 (`MSVC 19.44.35226.0`, `CUDA 12.8.93`), comparing base `0ffceb1fd` vs PR #7 `8012dc756`:

- **`ModularSpillGate` (`86-real`):** **PASS** on both `0ffceb1fd` and `8012dc756` (`10` modular CUDA objects, `130` entries, `0` violations, `0` stack frames, `0` outside `SpillGate`, `0` errors).
- **`SpillGate` (`86-real`, all 7 `ampere-products`):**
  - Base `0ffceb1fd`: `124` CUDA objects, `9670` entries, `520` spilling entries (`PASS`, `0` blocked).
  - PR #7 `8012dc756`: `124` CUDA objects, `9670` entries, `520` spilling entries — **0 added entries, 0 removed entries, 0 new spilling entries**.
  - Note: `check_ptxas_spills.py --compare-upstream` flags `349` pre-existing upstream spills as `changed source or header` (`native_mmvq.cu`: `286`, `iq_kernels.cu`: `60`, `qsa_select.cu`: `2`, `verify_kernels.cu`: `1`) solely because those untouched `.cu` files transitively include the modified host header `engine/include/strata/core/rtx30_q4.hpp`; PR #7 modifies no `.cu` or device code.

As a reminder on cross-architecture scope, the `rtx30_q4.hpp` / `generate.cpp` init-order fix and the Windows `nvml.dll` pre-context probe in `rtx30_firstuse.hpp` also benefit Ampere (`sm_86`) and other NVIDIA GPUs on Windows (replacing the previous `#if !defined(_WIN32)` stub).
