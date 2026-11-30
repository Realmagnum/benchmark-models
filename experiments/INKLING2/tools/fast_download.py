#!/usr/bin/env python3
"""Resumable parallel HF download for INKLING2 intake.

The host's per-connection rate to HF is low (~150 KiB/s), but ~128 parallel
ranges reach ~2 MB/s. Large files are fetched in 8 MiB chunks into a
preallocated target and verified against the LFS SHA-256 from HF metadata.
"""
import hashlib
import json
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from huggingface_hub import HfApi

REPO = "alesha-pro/Inkling-2-Mini-GSQ-RCO-Uncensored-GGUF"
LOCAL = Path(r"D:\AI\models\hf\alesha-pro\Inkling-2-Mini-GSQ-RCO-Uncensored-GGUF")
EVIDENCE = Path(r"D:\AI\evidence\benchmark-models\INKLING2\intake")
CHUNK = 8 * 1024 * 1024
WORKERS = int(os.environ.get("IK2_DL_WORKERS", "128"))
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


def url_for(name):
    return f"https://huggingface.co/{REPO}/resolve/main/{name}"


def fetch_range(url, start, end, attempts=5):
    last = None
    for a in range(attempts):
        try:
            req = urllib.request.Request(url, headers={"Range": f"bytes={start}-{end}"})
            with urllib.request.urlopen(req, timeout=300) as r:
                data = r.read()
            if len(data) == end - start + 1:
                return data
            last = f"short read {len(data)}"
        except Exception as exc:
            last = f"{type(exc).__name__}: {exc}"
        time.sleep(2 * (a + 1))
    raise RuntimeError(f"range {start}-{end} failed: {last}")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def download_big(name, size, expected):
    dest = LOCAL / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    chunks = (size + CHUNK - 1) // CHUNK
    state_path = EVIDENCE / (name.replace("/", "_") + ".chunks.json")
    done = set()
    if state_path.is_file():
        try:
            done = set(json.loads(state_path.read_text()))
        except Exception:
            done = set()
    if not dest.exists() or dest.stat().st_size != size:
        with open(dest, "wb") as f:
            f.truncate(size)
    url = url_for(name)
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futures = {}
        for i in range(chunks):
            if i in done:
                continue
            start = i * CHUNK
            end = min(size, start + CHUNK) - 1
            futures[ex.submit(fetch_range, url, start, end)] = i
        pending = set(futures)
        while pending:
            for fut in as_completed(list(pending)):
                pending.discard(fut)
                i = futures[fut]
                data = fut.result()
                start = i * CHUNK
                with open(dest, "r+b") as f:
                    f.seek(start)
                    f.write(data)
                done.add(i)
                if len(done) % 32 == 0:
                    state_path.write_text(json.dumps(sorted(done)))
                    done_mb = len(done) * CHUNK / 1e6
                    print(f"{name}: {len(done)}/{chunks} chunks ({done_mb:.0f} MB) "
                          f"{time.time()-t0:.0f}s", flush=True)
    state_path.write_text(json.dumps(sorted(done)))
    actual = sha256(dest)
    ok = actual == expected
    print(f"{name}: sha256={actual} match={ok} seconds={time.time()-t0:.0f}", flush=True)
    if not ok:
        raise SystemExit(f"SHA256 mismatch for {name}: {actual} != {expected}")
    return dest


def download_small(name):
    dest = LOCAL / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url_for(name), headers={"User-Agent": "benchmark-models-intake"})
    with urllib.request.urlopen(req, timeout=300) as r, open(dest, "wb") as f:
        f.write(r.read())
    return dest


def main():
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    info = HfApi().model_info(REPO, files_metadata=True)
    remote = {s.rfilename: s for s in info.siblings}
    out = {
        "experiment": "INKLING2", "collected_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "repo": REPO, "repo_sha": info.sha, "files": {},
    }
    for name in FILES:
        meta = remote[name]
        expected = getattr(meta.lfs, "sha256", None) if meta.lfs else None
        t0 = time.time()
        if meta.size and meta.size > 64 * 1024 * 1024 and expected:
            path = download_big(name, meta.size, expected)
        else:
            path = download_small(name)
        actual = sha256(path)
        rec = {
            "path": str(path), "bytes": os.path.getsize(path), "sha256": actual,
            "expected_sha256": expected, "hash_match": expected is None or expected == actual,
            "seconds": round(time.time() - t0, 1),
        }
        out["files"][name] = rec
        print(f"DONE {name}: {rec['bytes']} bytes match={rec['hash_match']}", flush=True)
        (EVIDENCE / "intake.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
