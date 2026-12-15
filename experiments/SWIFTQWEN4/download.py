#!/usr/bin/env python3
"""Resumable parallel-range downloader for HF/GitHub artifacts (SWIFTQWEN4).

The host's single-connection rate to HF and GitHub is low and unstable; N parallel
ranges raise aggregate throughput. Chunk state is persisted next to the part file.

Usage:
  python download.py hf --repo ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF \
      --file ngram/Qwen4-35B-A3B-ngram-Q8_0.gguf --dest D:/AI/models/... --workers 24
  python download.py url --url https://... --dest D:/... --size 123 --sha256 abc --workers 24
"""
import argparse
import hashlib
import json
import os
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

CHUNK = 8 * 1024 * 1024
_print_lock = threading.Lock()


def log(*a):
    with _print_lock:
        print(*a, flush=True)


def fetch_range(urls, start, end, attempts=10):
    headers = {"Range": f"bytes={start}-{end}", "User-Agent": "benchmark-models-intake/1"}
    expect = end - start + 1
    last = None
    for a in range(attempts):
        try:
            req = urllib.request.Request(urls[a % len(urls)], headers=headers)
            with urllib.request.urlopen(req, timeout=180) as r:
                buf = bytearray()
                while len(buf) < expect:
                    chunk = r.read(min(1 << 20, expect - len(buf)))
                    if not chunk:
                        break
                    buf += chunk
            if len(buf) == expect:
                return bytes(buf)
            last = f"short read {len(buf)}/{expect}"
        except Exception as exc:
            last = f"{type(exc).__name__}: {exc}"
        time.sleep(min(2 * (a + 1), 20))
    raise RuntimeError(f"range {start}-{end} failed: {last}")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def hf_meta(repo, name):
    api = f"https://huggingface.co/api/models/{repo}?blobs=true"
    req = urllib.request.Request(api, headers={"User-Agent": "benchmark-models-intake/1"})
    with urllib.request.urlopen(req, timeout=120) as r:
        info = json.loads(r.read())
    for s in info.get("siblings", []):
        if s.get("rfilename") == name:
            lfs = s.get("lfs") or {}
            return info.get("sha"), s.get("size"), lfs.get("sha256")
    raise SystemExit(f"{name} not found in {repo}")


def download(urls, dest, size, expected, workers, chunk):
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    name = dest.name
    part = dest.with_name(name + ".part")
    state_path = dest.with_name(name + ".chunks.json")
    done = set()
    if state_path.is_file():
        try:
            done = set(json.loads(state_path.read_text()))
        except Exception:
            done = set()
    have = part.stat().st_size if part.exists() else 0
    if have != size:
        with open(part, "wb") as f:
            f.truncate(size)
        if have and not done:
            done = set(range(have // chunk))
    chunks = (size + chunk - 1) // chunk
    total = len(done)
    todo = [i for i in range(chunks) if i not in done]
    log(f"{name}: {total}/{chunks} chunks present, {len(todo)} to fetch, {size/1e9:.2f} GB")
    t0 = time.time()
    start_bytes = total * chunk
    with ThreadPoolExecutor(max_workers=workers) as ex:
        retry = list(todo)
        for attempt in range(1, 6):
            if not retry:
                break
            log(f"{name}: pass {attempt}, {len(retry)} chunks to fetch")
            futures = {}
            for i in retry:
                start = i * chunk
                end = min(size, start + chunk) - 1
                futures[ex.submit(fetch_range, urls, start, end)] = i
            failed = []
            for fut in as_completed(futures):
                i = futures[fut]
                try:
                    data = fut.result()
                except Exception as exc:
                    log(f"{name}: chunk {i} failed: {exc}")
                    failed.append(i)
                    continue
                with open(part, "r+b") as f:
                    f.seek(i * chunk)
                    f.write(data)
                done.add(i)
                if len(done) % 8 == 0:
                    state_path.write_text(json.dumps(sorted(done)))
                    done_bytes = len(done) * chunk
                    rate = (done_bytes - start_bytes) / max(1e-9, time.time() - t0) / 1e6
                    log(f"{name}: {len(done)}/{chunks} ({done_bytes/1e9:.2f} GB) {rate:.2f} MB/s")
            state_path.write_text(json.dumps(sorted(done)))
            retry = failed
    if retry:
        raise SystemExit(f"{name}: {len(retry)} chunks still failing; state saved")
    if part.stat().st_size != size:
        raise SystemExit(f"size mismatch: {part.stat().st_size} != {size}")
    if dest.exists():
        dest.unlink()
    part.replace(dest)
    state_path.unlink(missing_ok=True)
    actual = sha256(dest)
    ok = (expected is None) or (actual == expected)
    log(f"{name}: sha256={actual} expected={expected} match={ok} seconds={time.time()-t0:.0f}")
    if not ok:
        raise SystemExit(f"SHA256 mismatch for {name}")
    return dest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["hf", "url"])
    ap.add_argument("--repo")
    ap.add_argument("--file")
    ap.add_argument("--url", action="append")
    ap.add_argument("--dest", required=True)
    ap.add_argument("--size", type=int)
    ap.add_argument("--sha256")
    ap.add_argument("--workers", type=int, default=24)
    ap.add_argument("--chunk-mb", type=int, default=8)
    args = ap.parse_args()
    chunk = args.chunk_mb * 1024 * 1024
    if args.mode == "hf":
        rev, size, sha = hf_meta(args.repo, args.file)
        urls = [f"https://huggingface.co/{args.repo}/resolve/{rev}/{args.file}?download=true"]
        log(f"repo={args.repo} rev={rev} size={size} sha={sha}")
    else:
        urls = args.url
        size = args.size
        sha = args.sha256
    if size is None:
        raise SystemExit("size is required")
    download(urls, args.dest, size, sha, args.workers, chunk)


if __name__ == "__main__":
    main()


