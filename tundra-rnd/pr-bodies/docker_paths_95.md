## Problem and result

The Docker context list still includes `docs/MANAGEMENT_PROTOCOL.md` and `docs/TERMINAL_LAUNCH.md`. The context script can return zero even when those files are absent. Remove both entries, verify every listed source path exists, and check for the actual Terminal entry point in the assembled context.

## Related issue

Docker follow-up to #95. Independent of the release README fix.

## Scope and cleanroom

Context script and its tests only. MIT-only, no external code or dependencies. AI-assisted; the coding agent reviewed the diff and ran the checks below. Submitted for human review.

## Validation

Windows 11, Git Bash, Python 3.12, base `d32af75c8`, head `28c9c2934`. CPU only.

```sh
bash -n tools/docker/build.sh
python -B -m pytest -q -p no:cacheprovider terminal/tests/terminal/test_docker_files.py -k 'build_script_exits_zero_after_assembling_a_context or build_script_copies_everything_the_terminal_package_needs or test_shell_scripts_parse'
```

**Passed:** 3 focused tests on head, shell syntax, `git diff --check` and GitHub SpillGate. Repeated the pytest selection on a local merge with `c30b4d86b`: 3 passed, 22 deselected.

**Failed:** on base, `test_build_script_exits_zero_after_assembling_a_context` looks for the deleted launch guide.

**Not run:** Docker image build or full repository suite. Validation stops at context assembly.

### Repository checks on this head

Passed on Ubuntu (WSL):

`sh
python3 tools/check_no_ggml.py --sources
python3 downstream/gate/check_licenses.py
python3 downstream/sync/modular_check.py
python3 downstream/ci/validate.py
python3 downstream/profiles/validate.py
python3 -B -m pytest -q -rs -p no:cacheprovider tools/ampere_gate downstream
`

375 passed, 1 Windows-only test skipped after installing the pinned tokenizers==0.23.3 (missing in the initial environment).

Windows 11: the five script checks passed. The same pytest suite on both this head and unmodified d32af75c8 had 364 passed, 10 skipped and the same two failures: test_nightly_workflow_and_docker_smoke (WinError 193 launching a shell script) and test_ampere_closure_and_gate_wiring (Windows vs POSIX path separators). Neither test was modified here.

## Quality and parity

N/A: no engine or model changes.
