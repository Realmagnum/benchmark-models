#!/usr/bin/env python3
"""Prepare one SWIFTQWEN4 variant: pack + MTP runtime + serve profiles.

Runs Strata's own tools against shard 1 (native GSQ-RCO path, no trunk split copy):
  iq_pack.py --gguf shard1 --out pack --compat-bf16
  qwen4_mtp_rt.py --gguf shard1 --out mtp --experts q4_0
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

TOOLS = Path(r"D:/AI/projects/strata-qwen4-opt/alesha-pro-Strata-3c7556d/terminal/tools")
HERE = Path(__file__).resolve().parent


def run(cmd):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-4000:]); print(r.stderr[-4000:])
        raise SystemExit(f"command failed: {cmd[1]} ({r.returncode})")
    return r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", required=True)
    ap.add_argument("--shard", required=True)
    ap.add_argument("--out-root", required=True)
    ap.add_argument("--ple", required=True)
    ap.add_argument("--expert-profile", required=True)
    ap.add_argument("--python", default=sys.executable)
    args = ap.parse_args()

    root = Path(args.out_root)
    pack = root / "pack"
    mtp = root / "mtp-rt-q4"
    pack.mkdir(parents=True, exist_ok=True)

    if not (pack / "index.txt").exists():
        run([args.python, TOOLS / "iq_pack.py", "--gguf", args.shard, "--out", pack, "--compat-bf16"])
    else:
        print("pack exists, skipped")

    if not (mtp / "experts.bin").exists():
        run([args.python, TOOLS / "qwen4_mtp_rt.py", "--gguf", args.shard, "--out", mtp, "--experts", "q4_0"])
    else:
        print("mtp exists, skipped")

    tokenizer = pack / "tokenizer"
    if not (tokenizer / "tokenizer.json").exists():
        src = Path(args.shard).parent / "tokenizer"
        if (src / "tokenizer.json").exists():
            shutil.copytree(src, tokenizer, dirs_exist_ok=True)
        else:
            raise SystemExit("no tokenizer in pack or next to the shard")

    prof_dir = HERE / "profiles" / args.variant
    run([args.python, HERE / "make_profiles.py", "--variant", args.variant,
         "--pack", pack, "--shard", args.shard, "--ple", args.ple,
         "--mtp", mtp, "--profile-bin", args.expert_profile,
         "--tokenizer", tokenizer, "--out", prof_dir])

    summary = {"variant": args.variant, "shard": args.shard, "pack": str(pack), "mtp": str(mtp),
               "tokenizer": str(tokenizer), "profiles": str(prof_dir)}
    (root / "prepared.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
