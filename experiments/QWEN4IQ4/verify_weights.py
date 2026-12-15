"""Verify pinned Qwen4 IQ4 GGUF shards; no network or modification of inputs."""
import argparse
import hashlib
from pathlib import Path

FILES = {
    'Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf': (20516282464, '513d029c8c267ee07c9d6742dd9958629bb73d4046604524ce3a6734b813120c'),
    'Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf': (11520258240, '419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4'),
}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, help='Directory containing both shards')
    args = parser.parse_args()
    valid = True
    for name, (size, expected) in FILES.items():
        path = args.directory / name
        if not path.is_file() or path.stat().st_size != size:
            print(f'{name}: missing or incomplete', flush=True)
            valid = False
            continue
        with path.open('rb') as f:
            actual = hashlib.file_digest(f, 'sha256').hexdigest()
        print(f'{name}: sha256={actual}, match={actual == expected}', flush=True)
        valid &= actual == expected
    return 0 if valid else 1

if __name__ == '__main__':
    raise SystemExit(main())
