#!/usr/bin/env python3
"""Compare the blk.40 MTP tensors of a Qwen4 GGUF with the Dec-7 patch bytes.

The patch bin holds the updated blk.40 tensors (Q4_K/BF16 indexer) in the order and
offsets of the ISTA IQ3_XXS file. Swift's file has the same tensor shapes, so each
tensor is compared by name, not by file offset.
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, r"D:\AI\runtimes\strata-0.2.30\tools")
from gguf_reader import GGUFFile  # noqa: E402

PATCH_BIN = Path(r"D:\AI\models\qwen4-mtp-dec7\mtp-patch-20261207.bin")
PATCH_JSON = Path(r"D:\AI\models\qwen4-mtp-dec7\mtp-patch-20261207.json")
FIX = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}


def tensor_size(shape, type_id):
    n = 1
    for d in shape:
        n *= int(d)
    block = None
    bits = None
    if type_id == 0:   # F32
        return n * 4
    if type_id == 1:   # F16
        return n * 2
    if type_id == 30:  # BF16
        return n * 2
    return None


def main(paths):
    manifest = json.loads(PATCH_JSON.read_text(encoding="utf-8-sig") or PATCH_JSON.read_text(encoding="utf-8"))
    targets = [(t["name"], t["patch_offset"], t["length"]) for t in manifest["builds"][1]["tensors"]]
    patch = PATCH_BIN.read_bytes()
    for path in paths:
        g = GGUFFile(Path(path))
        info = {t.name: t for t in g.tensors}
        same = diff = missing = 0
        print(f"== {Path(path).name}")
        with open(path, "rb") as fh:
            for name, poff, plen in targets:
                t = info.get(name)
                if t is None:
                    print("  missing", name)
                    missing += 1
                    continue
                size = tensor_size(t.shape, t.type_id)
                fh.seek(g.data_start + int(t.offset))
                data = fh.read(plen if size is None else size)
                ref = patch[poff:poff + plen]
                if hashlib.sha256(data).digest() == hashlib.sha256(ref).digest():
                    same += 1
                else:
                    diff += 1
                    print(f"  differs {name}: file {len(data)} B, patch {len(ref)} B")
        print(f"  same={same} diff={diff} missing={missing} of {len(targets)}")


if __name__ == "__main__":
    main(sys.argv[1:])
