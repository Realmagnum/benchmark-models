## [Other] Make nightly smoke and modular gate tests portable to Windows

Two checks in `python -m pytest tools/ampere_gate downstream` fail on Windows x64 at `2c2b251d6` even with MSVC, Git Bash, CUDA 12.8 and Ninja on PATH:

- `test_nightly_workflow_and_docker_smoke`: `CreateProcess` cannot execute the shell script directly (WinError 193). Use the same `bash` interpreter as the preceding syntax checks and pass forward-slash paths.
- `test_ampere_closure_and_gate_wiring`: Ninja prints CMake's `--source` path with forward slashes. Compare against `engine.as_posix()`.

Both assertions remain active. No change to release or engine code. On Windows 11 with NTFS temporary storage, the suite went from 362 passed, 2 failed, 10 skipped to 364 passed, 10 skipped. The Docker command was tested in dry-run mode only. Linux not run locally.

Retested the patch on v0.3.1 (`c45443fc4`) in an isolated worktree: 365 passed, 10 skipped. The before/after comparison above is for v0.3.0 only.
