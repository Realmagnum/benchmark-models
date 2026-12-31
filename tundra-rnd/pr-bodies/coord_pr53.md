@dexloom Re: @alesha-pro's request to settle overlaps with #6, #7, and #8 before splitting #53:

- **#8 (Ready, `+2` lines in `engine/CMakePresets.json`)** provides the minimal `ada-89` preset matching `ampere-*` (`downstream/cmake/overlay.cmake`, `89-real`, and all 4 targets: `strata`, `strata-nemochonk`, `strata-dsv41`, `strata-glimmer`). If your split PRs build on #8 for the preset, we avoid duplicating `ada-89` in `CMakePresets.json`.
- **#7 (Ready)** covers the cross-arch init-order fix in `generate.cpp` / `rtx30_q4.hpp`, `STRATA_RTX30_Q4_EXACT=1` on discrete Ada, and the early pre-context NVML `CUDA_MODULE_LOADING=LAZY` check.
- **#55 (Ready)** covers bit-exact `STRATA_CPU_IQ_ALL_EXACT1=1` on `sm_89`.
- **#6** is being moved to **Draft** pending 128K multi-needle recall testing on `sm_89`, **#54** (`MMVQ_IL` / `ad102_b6_on`) remains **Draft**, and **#56** (`STRATA_ADAPT_FETCH=2` at 16 GiB) is closed.

When you split out the `gemm_ada_fp8.cuh` / `STRATA_RTX40_Q4` and Glimmer `sm_89` PRs, I'm happy to run `unset` / `off` / `exact` / `fast` verification and A-B-B-A benchmarks on a smaller Ada card (**RTX 4060 Ti 16 GB AD106**, Windows 11, CUDA 12.8.93) to complement your RTX 4090 numbers.
