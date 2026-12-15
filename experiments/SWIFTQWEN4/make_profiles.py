#!/usr/bin/env python3
"""Generate isolated Strata serve profiles for one SWIFTQWEN4 variant.

Example:
  python make_profiles.py --variant base --pack F:/.../pack --shard F:/.../shard1.gguf \
      --ple D:/.../ngram-Q8_0.gguf --mtp F:/.../mtp-rt-q4 --profile-bin F:/.../expert-profile-balanced-40x256.bin \
      --tokenizer F:/.../pack/tokenizer --out profiles/base
"""
import argparse
import json
from pathlib import Path

ENGINE = "D:/AI/projects/strata-qwen4-opt/build-sm89-cu128/Release/strata.exe"
CWD = "D:/AI/projects/strata-qwen4-opt/alesha-pro-Strata-3c7556d/terminal"
LIB = "D:/AI/projects/strata-qwen4-opt/build-sm89-cu128/Release"


def profile(name, args, tokenizer, engine, cwd, lib):
    return {
        "exe": engine, "cwd": cwd, "lib_dirs": [lib],
        "tokenizer": tokenizer, "model_name": name,
        "host": "127.0.0.1", "open_browser": False, "parallel": 1, "drafting": "mtp",
        "args": args,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", required=True)
    ap.add_argument("--pack", required=True)
    ap.add_argument("--shard", required=True)
    ap.add_argument("--ple", required=True)
    ap.add_argument("--mtp", required=True)
    ap.add_argument("--profile-bin", required=True)
    ap.add_argument("--tokenizer", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--prefill", default="auto:8192")
    ap.add_argument("--ple-io", default="ram")
    ap.add_argument("--engine", default=ENGINE)
    ap.add_argument("--cwd", default=CWD)
    ap.add_argument("--lib-dir", default=LIB)
    ap.add_argument("--native-dense", action="store_true")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    base = [
        "--pack", args.pack, "--native", args.shard, "--ple-gguf", args.ple,
        "--ple-io", args.ple_io, "--expert-profile", args.profile_bin,
        "--expert-cache", "auto", "--resident-budget-gib", "12",
        "--prefill", args.prefill, "--kv", "int8", "--vram-reserve-mib", "1200",
        "--conversation-cache-mib", "0", "--prompt-cache", "0",
    ]
    if args.native_dense:
        base += ["--native-dense-gguf", args.shard]
    spec_args = ["--spec", "2", "--mtp", args.mtp, "--mtp-q4", "all", "--spec-min-p", "0.35"]
    name = f"qwen4-35b-a3b-{args.variant}-iq3-xxs"
    for ctx, tag in ((32768, "32k"), (65536, "64k"), (131072, "128k"), (262144, "256k")):
        (out / f"{tag}.json").write_text(json.dumps(
            profile(name, base + ["--max-context", str(ctx)] + spec_args, args.tokenizer, args.engine, args.cwd, args.lib_dir),
            ensure_ascii=False, indent=2), encoding="utf-8")
    for spec, tag in ((0, "nospec"), (2, "mtp2"), (4, "mtp4")):
        if spec == 0:
            extra = ["--spec", "0", "--suffix-draft", "0"]
        else:
            extra = ["--spec", str(spec), "--mtp", args.mtp, "--mtp-q4", "all", "--spec-min-p", "0.35"]
        (out / f"128k-{tag}.json").write_text(json.dumps(
            profile(name, base + ["--max-context", "131072"] + extra, args.tokenizer, args.engine, args.cwd, args.lib_dir),
            ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", sorted(p.name for p in out.glob("*.json")))


if __name__ == "__main__":
    main()

