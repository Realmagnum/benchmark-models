## Problem and result

`test_the_protocol_names_the_frozen_bundle` opens a page intentionally deleted in `f518f7c31`. Check the protocol ID and computed corpus SHA-256 against the values in `git show f518f7c31^:docs/BENCHMARK_PROTOCOL.md` instead. This catches accidental changes to the frozen requests even if the packaged manifest is regenerated. Obsolete prose checks are removed.

## Related issue

Inherited test follow-up to #95. Independent of quantization detection in #102.

## Scope and cleanroom

One test only. MIT-only, no external code or dependencies. AI-assisted; the coding agent reviewed the diff and ran the checks below. Submitted for human review.

## Validation

Windows 11, Python 3.12, base `d32af75c8`, head `e1af6d26f`. CPU only.

`python -B -m pytest -q -p no:cacheprovider terminal/tests/terminal/test_bench_standard.py::FixtureTests terminal/tests/terminal/test_bench_standard.py::DocsAndPackagingTests`

**Passed:** 8 focused tests on head, `git diff --check` and GitHub SpillGate. On a local merge with `c30b4d86b`, including the new quantization tests, `python -B -m pytest -q -p no:cacheprovider terminal/tests/terminal/test_bench_standard.py` passed all 76 tests.

**Failed:** on base, the old test raises `FileNotFoundError` for `docs/BENCHMARK_PROTOCOL.md`.

**Not run:** full repository suite or inference. No changes to the benchmark runner, fixtures or manifest.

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

N/A: test only, no model math or kernels changed.
