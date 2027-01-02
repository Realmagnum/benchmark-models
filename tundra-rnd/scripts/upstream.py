"""Compare a pinned campaign with an exact Tundra commit. Never switch working trees."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from ab_tundra import store
from campaign import RAW, ROOT


def latest(source):
    # Resolve once: even if main advances during fetch, review exactly this pair.
    url = 'https://github.com/alesha-pro/Tundra.git'
    head, ref = subprocess.check_output(['git', 'ls-remote', '--exit-code', url, 'refs/heads/main'],
                                        text=True, timeout=60).split()
    if ref != 'refs/heads/main' or not re.fullmatch('[a-f0-9]{40}', head):
        raise ValueError('Unexpected upstream ref')
    subprocess.run(['git', '-c', f'safe.directory={source.as_posix()}', '-C', source, 'fetch',
                    '--no-tags', '--no-write-fetch-head', '--no-recurse-submodules', url, head], check=True, timeout=180)
    return head


def inspect(source, head, config):
    base = config['base']
    if not all(re.fullmatch('[a-f0-9]{40}', sha) for sha in (base, head)):
        raise ValueError('Supply full commit IDs')
    git = ['git', '-c', f'safe.directory={source.as_posix()}', '-c', 'core.autocrlf=false', '-C', source]
    subprocess.run([*git, 'merge-base', '--is-ancestor', base, head], check=True)
    paths = subprocess.check_output([*git, 'diff', '--name-only', '--no-renames', '-z', base, head])
    changed = set(paths.decode().split('\0')) - {''}
    result = {'base': base, 'head': head, 'files': len(changed), 'watch': {}, 'patches': {}}
    remaining = {p for p in changed if p.startswith('engine/')}
    for group, rule in config['watch'].items():
        hits = sorted(p for p in changed if any(p == prefix or (prefix.endswith('/') and p.startswith(prefix))
                                               for prefix in rule['paths']))
        if hits:
            result['watch'][group] = {'review': rule['review'], 'paths': hits}
            remaining.difference_update(hits)
    result['other_engine_paths'] = sorted(remaining)
    RAW.mkdir(parents=True, exist_ok=True)
    # Each patch stack is checked independently on pristine HEAD. An empty overlap
    # cannot prove safety: a changed caller, header or default can alter execution.
    with tempfile.TemporaryDirectory(dir=RAW) as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / 'index'))
        subprocess.run([*git, 'read-tree', head], env=env, check=True)
        for patch in sorted((ROOT / 'patches').glob('*.patch')):
            data = patch.read_bytes().replace(b'\r\n', b'\n')
            targets = {p for pair in re.findall(r'^diff --git a/(\S+) b/(\S+)', data.decode('utf-8'), re.M)
                       for p in pair}
            if not targets:
                raise ValueError(f'No patch targets: {patch.name}')
            depends = config.get('patch_dependencies', {}).get(patch.name, [])
            # Check the follow-up only on its draft. An incompatible draft
            # must remain a review item rather than breaking the entire radar.
            blocked = None
            for dep in depends:
                check = subprocess.run([*git, 'apply', '--cached', '-'], env=env, capture_output=True,
                                       input=(ROOT / 'patches' / dep).read_bytes().replace(b'\r\n', b'\n'))
                if check.returncode == 1:
                    blocked = dep
                    break
                check.check_returncode()
            def applies(*args):
                check = subprocess.run([*git, 'apply', '--check', '--cached', *args, '-'],
                                       input=data, capture_output=True, env=env)
                if check.returncode not in (0, 1):
                    check.check_returncode()
                return check.returncode == 0
            state = 'review' if blocked else 'applies' if applies() else 'reverse-applies' if applies('-R') else 'review'
            result['patches'][patch.name] = {'check': state, 'overlap': sorted(targets & changed),
                                             'sha256_lf': hashlib.sha256(data).hexdigest()}
            if depends:
                result['patches'][patch.name]['after'] = depends
                if blocked:
                    result['patches'][patch.name]['blocked_by'] = blocked
                subprocess.run([*git, 'read-tree', '--reset', head], env=env, check=True)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('head', help='Full SHA available locally, or main to fetch upstream')
    parser.add_argument('--source', type=Path, default=Path('D:/!Projects/Tundra'))
    args = parser.parse_args()
    source = args.source.resolve()
    head = latest(source) if args.head == 'main' else args.head
    data = inspect(source, head, json.loads((ROOT / 'campaign.json').read_bytes()))
    folder = RAW / 'radar' / data['base'] / data['head']
    folder.mkdir(parents=True, exist_ok=True)
    store(folder / 'impact.json', data)
    print(json.dumps(data, indent=2))
