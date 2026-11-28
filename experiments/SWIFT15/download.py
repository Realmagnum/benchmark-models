"""Pinned, resumable download; never starts without capacity for the full set."""
import argparse
import hashlib
import json
import pathlib
import shutil
import urllib.request
import urllib.error
import concurrent.futures
import threading
import time

REPO = 'ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF'
REV = '99bb8f7f95c7aa7b24a36a7786a4f657b30f5d3d'
ROOT = pathlib.Path('D:/AI/models/hf') / REPO / 'IQ2_XS'
FILES = [
    ('Swift-Qwen3.8-Flash-Next-GSQ-RCO-IQ2_XS-00001-of-00002.gguf', 39788473344, 'ca3b302d3d1eb6eddce3ea4acc79854e6cc5fdc0583e374a6a8b6bb67327743b'),
    ('Swift-Qwen3.8-Flash-Next-GSQ-RCO-IQ2_XS-00002-of-00002.gguf', 28363693824, 'e4996a6de18fd49c58d9a0040fcfd73787db6407c51973f29884bee7b14c9dbb'),
]

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def ranges(workers):
    """Explicit 1 MiB ranges, persisted bitmap, final size and SHA verification."""
    ROOT.mkdir(parents=True, exist_ok=True)
    chunk = 1024**2
    for name, size, sha in FILES:
        target = ROOT / name
        if target.exists():
            if target.stat().st_size != size or digest(target) != sha:
                raise SystemExit('Existing target verification failed')
            print('VERIFIED', name, flush=True)
            continue
        part = ROOT / (name + '.part')
        state = ROOT / (name + '.ranges.json')
        if state.exists():
            done = set(json.loads(state.read_text()))
        else:
            have = part.stat().st_size if part.exists() else 0
            done = set(range(have // chunk))
            # A legacy contiguous partial may end mid-chunk; overwrite that tail.
        state.write_text(json.dumps(sorted(done)))
        with part.open('r+b' if part.exists() else 'wb') as f:
            f.truncate(size)
        url = f'https://huggingface.co/{REPO}/resolve/{REV}/{name}?download=true'
        lock = threading.Lock()
        url_lock = threading.Lock()
        resolved = [None, 0.0]
        def signed_url(force=False):
            with url_lock:
                if force or resolved[0] is None or time.monotonic() - resolved[1] > 1200:
                    with urllib.request.urlopen(urllib.request.Request(url, headers={'Range': 'bytes=0-0'}), timeout=60) as r:
                        resolved[:] = [r.geturl(), time.monotonic()]
                return resolved[0]
        signed_url()
        start = time.monotonic()
        initial = len(done)
        print('RANGES', name, 'completed_MiB', initial, 'workers', workers, flush=True)
        def transfer(i):
            a, b = i * chunk, min((i + 1) * chunk, size) - 1
            for attempt in range(6):
                try:
                    req = urllib.request.Request(signed_url(), headers={'Range': f'bytes={a}-{b}'})
                    with urllib.request.urlopen(req, timeout=60) as r:
                        if r.status != 206 or not r.headers.get('Content-Range', '').startswith(f'bytes {a}-{b}/'):
                            raise RuntimeError('Incorrect Content-Range')
                        data = r.read(b - a + 1)
                    if len(data) != b - a + 1:
                        raise RuntimeError('Short range')
                    with part.open('r+b') as f:
                        f.seek(a)
                        f.write(data)
                    with lock:
                        done.add(i)
                        tmp = state.with_suffix('.tmp')
                        tmp.write_text(json.dumps(sorted(done)))
                        tmp.replace(state)
                        if (len(done) - initial) % 64 == 0:
                            rate = (len(done) - initial) / max(1, time.monotonic() - start)
                            print('PROGRESS', name, f'{len(done)*chunk/size:.2%}', f'{rate:.2f} MiB/s', flush=True)
                    return
                except Exception as error:
                    if isinstance(error, urllib.error.HTTPError) and error.code in (401, 403):
                        signed_url(force=True)
                    if attempt == 5:
                        raise RuntimeError(f'Range {i} failed: {type(error).__name__}') from None
                    time.sleep(min(2**attempt, 8))
        todo = (i for i in range((size + chunk - 1) // chunk) if i not in done)
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(transfer, todo))
        print('HASHING', name, flush=True)
        if part.stat().st_size != size or digest(part) != sha:
            raise SystemExit('SHA mismatch; range bitmap and partial retained')
        part.rename(target)
        print('VERIFIED', name, sha, flush=True)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--download', action='store_true')
    p.add_argument('--check', action='store_true')
    p.add_argument('--ranges', action='store_true', help='Parallel resumable HTTP ranges')
    p.add_argument('--workers', type=int, default=16)
    a = p.parse_args()
    need = 10 * 1024**3
    for name, size, sha in FILES:
        target = ROOT / name
        partial = ROOT / (name + '.part')
        existing = target if target.exists() else partial
        state = ROOT / (name + '.ranges.json')
        # Range files are preallocated (not sparse); their bytes already occupy disk.
        # Their download completeness is tracked only by the bitmap and final hash.
        have = existing.stat().st_size if existing.exists() else 0
        if have > size:
            raise SystemExit('Refusing oversized artifact: ' + str(existing))
        need += size - have
    parent = ROOT
    while not parent.exists():
        parent = parent.parent
    free = shutil.disk_usage(parent).free
    print(json.dumps({'revision': REV, 'free_bytes': free, 'required_bytes_including_reserve': need, 'fits': free >= need}))
    if free < need:
        raise SystemExit('BLOCKED: insufficient disk space; no weights downloaded')
    if not a.download:
        return
    if a.ranges:
        ranges(a.workers)
        return
    ROOT.mkdir(parents=True, exist_ok=True)
    for name, size, sha in FILES:
        target = ROOT / name
        partial = ROOT / (name + '.part')
        if target.exists():
            if target.stat().st_size != size or digest(target) != sha:
                raise SystemExit('Existing target failed verification: ' + str(target))
            continue
        offset = partial.stat().st_size if partial.exists() else 0
        if offset < size:
            req = urllib.request.Request(f'https://huggingface.co/{REPO}/resolve/{REV}/{name}')
            if offset:
                req.add_header('Range', f'bytes={offset}-')
            with urllib.request.urlopen(req, timeout=120) as r:
                if offset and (r.status != 206 or not r.headers.get('Content-Range', '').startswith(f'bytes {offset}-')):
                    raise SystemExit('Server did not honor resume range; partial preserved')
                with partial.open('ab' if offset else 'wb') as f:
                    shutil.copyfileobj(r, f, 8 * 1024 * 1024)
        if partial.stat().st_size != size or digest(partial) != sha:
            raise SystemExit('Downloaded artifact failed verification: ' + str(partial))
        partial.rename(target)
        print('VERIFIED', name, flush=True)
    print('Complete verified model; packing/inference gates remain')

if __name__ == '__main__':
    main()
