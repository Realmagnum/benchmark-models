"""Validate the storage migration registry without loading GPU models."""
import json
import os
import re
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def main():
    data = yaml.safe_load((ROOT / 'catalog_models.yaml').read_text(encoding='utf-8-sig'))
    failures = []
    ids = set()
    for artifact in data['artifacts']:
        target = Path(data['roots']['ai']) / artifact['path']
        source = Path(artifact.get('source_path', target))
        if artifact['id'] in ids:
            failures.append(f"duplicate id: {artifact['id']}")
        ids.add(artifact['id'])
        if not target.is_file() or not source.is_file():
            failures.append(f'missing source/target: {target}')
        elif not os.path.samefile(source, target):
            failures.append(f'physical identity changed: {target}')
        elif target.stat().st_size != artifact['bytes']:
            failures.append(f'size changed: {target}')
        else:
            raw = subprocess.run(['fsutil', 'file', 'queryfileid', str(target)], capture_output=True,
                                 text=True, errors='replace', check=False)
            match = re.search(r'0x[0-9a-fA-F]+', raw.stdout + raw.stderr)
            if not match or match.group(0).casefold() != str(artifact.get('file_id', '')).casefold():
                failures.append(f'file identity changed: {target}')
    result = {'artifacts': len(ids), 'failures': failures, 'passed': not failures}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(bool(failures))


if __name__ == '__main__':
    raise SystemExit(main())
