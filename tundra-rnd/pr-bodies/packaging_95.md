## Local follow-ups to #93 and #95

Base `627c54b6af12d4767a12bea67fd448be9b69b07e`. Two independent changes:

1. [Release README](../patches/12-terminal-readme-docs.patch): remove a pointer to a guide no longer shipped. Check documentation paths rendered for Windows, Linux and macOS against the payload and source tree.
2. [Docker context](../patches/13-docker-context-docs.patch): drop two deleted paths from `build.sh`. Check the listed paths exist and that the assembled context includes the Terminal entry point. Context creation itself previously returned zero; the old assertion expected a removed guide.

Reproduced both stale expectations on the base. With the changes, 15 passed, 22 deselected (Windows, Python 3.12, Git Bash). `bash -n tools/docker/build.sh` passed. No Docker image was built. The separate CLI build-string and desktop version failures in `ProductVersion` were present on the base and are outside this selection.

```sh
python -B -m pytest -q -p no:cacheprovider terminal/tests/terminal/test_docker_files.py terminal/tests/terminal/test_tuiqa_version.py::Readme terminal/tests/terminal/test_bundle_imports.py -k 'build_script_exits_zero_after_assembling_a_context or build_script_copies_everything_the_terminal_package_needs or test_shell_scripts_parse or Readme or test_bundle_imports'
```

### Separate test follow-up: frozen benchmark protocol

[15](../patches/15-bench-frozen-bundle.patch) on `9930b1f24`: `DocsAndPackagingTests` still opened `docs/BENCHMARK_PROTOCOL.md`, removed in `f518f7c31`. Pin the protocol ID and corpus SHA-256 recorded by the last version of that page. This still catches a changed fixture set even if its manifest was regenerated. The two packaging and fixture classes passed all 8 tests independently.

### Separate report fix: [#36](https://github.com/alesha-pro/Tundra/issues/36)

Overlap: [#102](https://github.com/alesha-pro/Tundra/pull/102) at `c997fbd05`. One remaining counterexample comes from `configs/catalog.json:585-588` on `d32af75c8`. `bench_standard.py:921-922` passes engine arguments to `model_files_from`, which sorts by basename. With no explicit override, the PR's regex still matches BF16 on the Engram file before the IQ2_XXS weights; DFly alone also matches Q8_0. Keep both in the hash set. Regression cases for the detector:

```python
names = sorted(["Hy4.1-flash-GSQ-RCO-IQ2_XXS.gguf", "Hy4.1-flash-Engram-BF16.gguf",
                "dfly-Hy4.1-flash-Q8_0.gguf", "mmproj-Hy4.1-flash-Q8_0.gguf"])
assert detect_quantization(names) == "IQ2_XXS"
assert detect_quantization([names[0], names[2], names[3]]) is None
```

[14](../patches/14-bench-model-quant.patch) on `9930b1f24`: `bench run` hashes all files but ignores auxiliary file names when inferring the model quant. With a Qwen4 n-gram file sorted before a Swift IQ3_XXS shard the old report said `IQ4_NL`. It also missed `FROST3.5` and could report the projector's `F16`. Tests cover both, sidecars alone, explicit overrides and ordinary quant names. With 14 alone the only failure was the removed protocol page, reproduced without 14. With both patches, `python -B -m pytest -q -p no:cacheprovider terminal/tests/terminal/test_bench_standard.py` passed (76 tests and 5 subtests).
