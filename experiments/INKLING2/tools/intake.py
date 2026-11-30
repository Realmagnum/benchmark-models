#!/usr/bin/env python3
"""INKLING2 intake: download the pinned HF pack files and record hashes.

Raw evidence: D:/AI/evidence/benchmark-models/INKLING2/intake/intake.json
Weights are never written into the Git working tree.
"""
import hashlib
import json
import os
import time
from pathlib import Path

from huggingface_hub import HfApi, hf_hub_download

REPO = "alesha-pro/Inkling-2-Mini-GSQ-RCO-Uncensored-GGUF"
LOCAL = Path(r"D:\AI\models\hf\alesha-pro\Inkling-2-Mini-GSQ-RCO-Uncensored-GGUF")
EVIDENCE = Path(r"D:\AI\evidence\benchmark-models\INKLING2\intake")
FILES = [
    "Inkling-2-Mini-GSQ-RCO-IQ3_S.gguf",
    "dspark-Inkling-2-Mini-Q8_0.gguf",
    "refusal-directions/Inkling-2-Mini-GSQ-RCO-IQ3_S-refusal-direction.gguf",
    "configs/ik2-mini-gsq-iq3s-uncensored.json",
    "tokenizer/chat_template.jinja",
    "tokenizer/merges.txt",
    "tokenizer/token_type.json",
    "tokenizer/tokenizer.json",
    "tokenizer/vocab.json",
    "README.md",
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    api = HfApi()
    info = api.model_info(REPO, files_metadata=True)
    remote = {
        s.rfilename: {
            "size": s.size,
            "sha256": getattr(s.lfs, "sha256", None) if s.lfs else None,
        }
        for s in info.siblings
    }
    out = {
        "experiment": "INKLING2",
        "collected_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "repo": REPO,
        "repo_sha": info.sha,
        "last_modified": str(info.lastModified),
        "files": {},
    }
    for name in FILES:
        t0 = time.time()
        path = hf_hub_download(REPO, name, local_dir=str(LOCAL))
        digest = sha256(path)
        expected = remote.get(name, {}).get("sha256")
        rec = {
            "path": str(path),
            "bytes": os.path.getsize(path),
            "sha256": digest,
            "expected_sha256": expected,
            "hash_match": (expected is None or expected == digest),
            "download_s": round(time.time() - t0, 1),
        }
        out["files"][name] = rec
        print(f"{name}: {rec['bytes']} bytes sha256={digest} match={rec['hash_match']}", flush=True)
    (EVIDENCE / "intake.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("wrote", EVIDENCE / "intake.json", flush=True)


if __name__ == "__main__":
    main()
