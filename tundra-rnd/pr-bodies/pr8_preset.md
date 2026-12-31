## Problem and result

Add a native Ada Lovelace (`sm_89`) CMake configure and build preset (`ada-89`) in `engine/CMakePresets.json`, separated from the L2/SM kernel selection changes (now split into a standalone Draft PR).

The `ada-89` preset mirrors the existing `ampere-*` presets:
- Includes `${sourceDir}/../downstream/cmake/overlay.cmake` via `CMAKE_PROJECT_strata_INCLUDE` so downstream branding (`tundra*` output names and startup banner) matches the package.
- Enables all three companion engines (`STRATA_BUILD_NEMOCHONK=ON`, `STRATA_BUILD_DSV41=ON`, `STRATA_BUILD_GLIMMER=ON`) and lists all four targets (`strata`, `strata-nemochonk`, `strata-dsv41`, `strata-glimmer`) in the `ada-89` build preset.
- Targets `CMAKE_CUDA_ARCHITECTURES="89-real"`, `STRATA_GEOMETRY=q4_lite`, `STRATA_WINDOW_MAX_T=16`, `STRATA_PORTABLE=OFF`, `STRATA_Q6K_EXPERTS=ON`.
- Leaves every `ampere-*` (`sm_86`) preset and non-Ada configuration completely untouched.

## Related issue

Addresses review feedback on #8 (split `ada-89` preset from `native_mmvq.cu` kernel selection changes and verify downstream overlay + Glimmer inclusion).

## Scope and cleanroom

- Single file changed: `engine/CMakePresets.json` (+2 lines, commit `2a0a86876` on base `0ffceb1fd`).
- No `ggml` or `llama.cpp` code added or modified.
- `sm_86` presets and behavior are untouched.

## Validation

Hardware / toolchain: Windows 11, VS 2022 Community (MSVC 19.44.35226.0), CUDA 12.8.93 (`nvcc` pinned to v12.8), Ninja, RTX 4060 Ti 16 GB (`sm_89`, driver 610.88).

**Passed:**
- `cmake --preset ada-89 -S engine -B F:\tundra-work\build-ada89` + `cmake --build ... --target strata strata-nemochonk strata-dsv41 strata-glimmer` (`rc=0`): built all four downstream-renamed binaries (`tundra.exe`, `tundra-nemochonk.exe`, `tundra-dsv41.exe`, `tundra-glimmer.exe`).
- `python tools/check_no_mmq.py` on all 4 built executables: `no MMQ symbol in 4 of 4 files`.
- `python tools/check_no_ggml.py --sources`: `0 problem(s)`.
- `python downstream/gate/check_licenses.py`: `errors=0`, `commit_markers=0`.
- `python downstream/sync/modular_check.py`, `python downstream/ci/validate.py`, `python downstream/profiles/validate.py`: all `rc=0`.

**Failed:**
- None.

**Not run:**
- Linux `ada-89` CI build (tested on Windows MSVC 19.44 + CUDA 12.8.93 only).
- `pytest`-based downstream suites (local Windows test host does not have `pytest` installed).

## Quality and parity

Build preset only; no runtime kernels, defaults, or numerical paths are changed.
