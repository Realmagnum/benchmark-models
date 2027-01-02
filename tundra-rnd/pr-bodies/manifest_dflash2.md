## Problem and result

`STRATA_MANIFEST` reported `engine.drafter=none-or-lookup` while the server was running DFlash2 with no MTP layer. Checking only the MTP path also hides DFlash2 when both are loaded.

Read `use_df2` after initialization and fallback. Report `dflash2` for fixed DFlash2, `auto` for per-request selection, and retain `mtp` / `none-or-lookup` when DFlash2 is inactive. This field describes the startup policy, not the drafter selected for an individual request.

## Related issue

Found during a local FROST3.5 run; reproduction below. No separate issue.

## Scope and cleanroom

One diagnostic field in `engine/src/program/generate.cpp`. MIT-only cleanroom, no external code or kernel changes. AI-assisted implementation and validation; human review pending.

## Validation

Base `26c83a6f6`, head `d9e25a2b0`. Reproduced on `c30b4d86b` (same engine tree as base) on Windows 11, RTX 4060 Ti 16 GB, CUDA 12.8.93. Set `STRATA_MANIFEST` to a new JSON path and start the Qwen4 FROST3.5 server with a compatible DFlash2 pack, `--draft dflash2 --draft-fallback none --spec 8 --draft-tap block-input --expert-cache 3212 --kv-resident 16384`. Compare `engine.drafter` with stderr: `DFlash2 drafter on`, `windows up to 8 tokens`, `no MTP layer is loaded`. The original manifest said `none-or-lookup`, window `8`.

**Passed:** `git diff --check HEAD^ HEAD`; `python -B -m pytest -q -p no:cacheprovider terminal/serve/test_drafting_retry.py terminal/tests/terminal/test_drafting.py terminal/tests/terminal/test_drafting_auto_mtp.py terminal/tests/terminal/test_drafting_auto_mtp_sm86.py` (98 tests, 2 subtests).

**Passed on Ubuntu (WSL):**

```sh
python3 tools/check_no_ggml.py --sources
python3 downstream/gate/check_licenses.py
python3 downstream/sync/modular_check.py
python3 downstream/ci/validate.py
python3 downstream/profiles/validate.py
python3 -B -m pytest -q -rs -p no:cacheprovider tools/ampere_gate downstream
```

376 passed, 1 Windows-only test skipped.

**Passed on Ada:** CUDA 12.8.93, `89-real`, `STRATA_WINDOW_MAX_T=16`. Built `strata`, `mmvq_il_parity`, `nv_defaults_test`, `adapt_fetch_default_test`, `rtx30_switch_test`, `rtx30_firstuse_test`. All four CPU tests passed; `tools/check_no_mmq.py --cuobjdump <cuobjdump> <six binaries>` reported CLEAN for all six.

| Patched `--serve` startup | Observed `engine.drafter` | Check |
|---|---|---|
| FROST3.5, `--draft dflash2 --draft-fallback none --spec 8` | `dflash2` | Inference, DFlash2 on, no MTP loaded |
| FROST3.5, drafting off | `none-or-lookup` | Inference |
| Swift, `--mtp <pack> --spec 4` | `mtp` | Inference |
| Swift, `--mtp <pack> --draft auto --draft-fallback mtp --draft-model <valid pack>` | `auto` | READY, both loaded; startup only |
| Same auto command with an intentionally missing draft pack | `mtp` | READY, stderr reported `The MTP drafts instead`; startup only |

**Passed:** [GitHub Ampere SpillGate](https://github.com/alesha-pro/Tundra/actions/runs/53221362822/job/164812544620) on `d9e25a2b0`.

**Not run:** physical Ampere inference, full Terminal and server suites. The two auto cases checked startup only.

## Quality and parity

The original and patched DFlash2 smoke requests returned the identical expected sequence with `stop`, 49 uncached input tokens, 292 output tokens and 254/259 draft tokens accepted each. The two other inference cases returned the same answer. No performance claim.
