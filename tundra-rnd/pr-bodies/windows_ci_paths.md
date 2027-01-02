## Problem and result

Two downstream checks fail on native Windows even with Git Bash, Ninja and MSVC available. Launch the Docker smoke dry run via Bash (already used for the syntax check) and compare the expected engine path with the forward slashes emitted by CMake in Ninja commands. Both tests still check the same output, including the Ampere gate arguments.

## Related issue

Found while validating other PRs on Windows. Reproduction below; no separate issue.

## Scope and cleanroom

Two lines in two Python tests. MIT-only cleanroom, no external code. AI-assisted implementation and checks; human review pending.

## Validation

**Failed on base `26c83a6f6`:** Windows 11, Python 3.12, VS 2022 x64 developer environment with Git for Windows `bin` first on PATH. The first test returned WinError 193 launching the shell script directly; the second expected backslashes in `--source`.

```sh
python -B -m pytest -q -p no:cacheprovider downstream/ci/test_assets.py::test_nightly_workflow_and_docker_smoke downstream/ci/test_modular_cmake.py::test_ampere_closure_and_gate_wiring
```

**Passed on `e078bb350`:** both reproductions passed. `python -B -m pytest -q -p no:cacheprovider tools/ampere_gate downstream`: Windows 366 passed, 11 skipped; Ubuntu (WSL) 376 passed, 1 Windows-only skip. Also passed on Ubuntu:

```sh
python3 tools/check_no_ggml.py --sources
python3 downstream/gate/check_licenses.py
python3 downstream/sync/modular_check.py
python3 downstream/ci/validate.py
python3 downstream/profiles/validate.py
```

**Not run:** Docker container execution, CUDA builds or inference for this test-only change.

## Quality and parity

No engine, compiler flags, spill policy or workflow changes. No performance claim.
