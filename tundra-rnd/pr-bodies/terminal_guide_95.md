## Problem and result

The release README still sends `strata launch` users to `docs/TERMINAL_LAUNCH.md`, which the archive no longer contains. Keep the command and its description, drop the dead pointer, and check any Markdown guides referenced by the Windows, Linux and macOS templates against both the payload and the source tree.

## Related issue

First follow-up to #95 after #93.

## Scope and cleanroom

README template and its regression test only. MIT-only, no external code or dependencies. AI-assisted; the coding agent reviewed the diff and ran the checks below. Submitted for human review.

## Validation

Windows 11, Python 3.12, base `d32af75c8`, head `b08b9a075`. CPU only.

`python -B -m pytest -q -p no:cacheprovider terminal/tests/terminal/test_tuiqa_version.py::Readme`

**Passed:** 3 focused tests on head, `git diff --check` and GitHub SpillGate. Also tested a local merge with `c30b4d86b`: the command above with `terminal/tests/terminal/test_bundle_imports.py` appended passed all 12 tests.

**Failed:** on base, `test_the_launch_doc_it_points_at_is_in_the_archive` requires the removed guide in the payload.

**Not run:** full repository suite, release builds or native Linux/macOS runs. The tests render the three templates on Windows.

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
