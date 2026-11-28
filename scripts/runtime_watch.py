#!/usr/bin/env python3
"""Read-only local and GitHub inventory for runtime watch (no model requests)."""
import argparse
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / 'docs/runtimes/watch/runtimes.yaml'
CONFIG = Path('D:/!Projects/llama-swap/config.yaml')
API = 'http://127.0.0.1:9292'


def request(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'runtime-watch/1.0', 'Accept': 'application/vnd.github+json'})
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            return {'ok': True, 'value': json.load(response)}
    except (OSError, ValueError, urllib.error.HTTPError) as exc:
        return {'ok': False, 'error': str(exc)}


def github(repo):
    prefix = 'https://api.github.com/repos/' + repo
    meta = request(prefix)
    releases = request(prefix + '/releases?per_page=5')
    result = {'repo': repo}
    if meta['ok']:
        branch = meta['value'].get('default_branch')
        result['default_branch'] = branch
        head = request(prefix + '/commits/' + branch) if branch else {'ok': False, 'error': 'no default branch'}
        result['head'] = head['value'].get('sha') if head['ok'] else None
        if not head['ok']:
            result['head_error'] = head['error']
    else:
        result['metadata_error'] = meta['error']
    if releases['ok']:
        result['releases'] = [{'tag': x['tag_name'], 'url': x['html_url'], 'published': x['published_at'],
            'prerelease': x['prerelease'], 'assets': [{'name': a['name'], 'updated': a['updated_at'],
            'size': a['size'], 'digest': a.get('digest')} for a in x.get('assets', [])]}
            for x in releases['value']]
    else:
        result['releases_error'] = releases['error']
    return result


def executable(path, allow_version=False):
    p = Path(path)
    if not p.is_file():
        return {'path': path, 'exists': False}
    h = hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    result = {'path': path, 'exists': True, 'bytes': p.stat().st_size, 'sha256': h.hexdigest()}
    if allow_version:
        try:
            proc = subprocess.run([str(p), '--version'], cwd=str(p.parent), capture_output=True,
                                  text=True, errors='replace', timeout=15)
            result['version'] = (proc.stdout + '\n' + proc.stderr).strip()[:1200]
            result['version_exit'] = proc.returncode
        except (OSError, subprocess.TimeoutExpired) as exc:
            result['version_error'] = str(exc)
    return result


def compare(old, new):
    """Compare facts, never interpret a version change as an upgrade recommendation."""
    result = {}
    for field, key in [('executables', 'id'), ('github', 'repo')]:
        before = {x[key]: x for x in old.get(field, [])}
        after = {x[key]: x for x in new.get(field, [])}
        changes = []
        for name in sorted(before.keys() | after.keys()):
            a, b = before.get(name), after.get(name)
            if a != b:
                changes.append({'id': name, 'before': a, 'after': b})
        result[field] = changes
    for field in ('startup_profile', 'live', 'models'):
        if old.get(field) != new.get(field):
            result[field] = {'before': old.get(field), 'after': new.get(field)}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='Write evidence JSON to this file; stdout otherwise')
    parser.add_argument('--offline', action='store_true', help='Skip GitHub requests')
    parser.add_argument('--compare', type=Path, help='Compare against a previous evidence JSON')
    args = parser.parse_args()
    registry = yaml.safe_load(REGISTRY.read_text(encoding='utf-8'))
    config = yaml.safe_load(CONFIG.read_text(encoding='utf-8'))
    models = []
    for model_id, model in config.get('models', {}).items():
        cmd = str(model.get('cmd', ''))
        refs = re.findall(r'(?i)[\w.-]+\.(?:ps1|json|py)', cmd)
        models.append({'id': model_id, 'entrypoints': refs})
    running = request(API + '/running')
    profiles = request(API + '/api/profiles')
    live = {'running': [x.get('model') for x in running['value'].get('running', [])]} if running['ok'] else {'running_error': running['error']}
    if profiles['ok']:
        active = profiles['value'].get('active')
        live['active_profile'] = active
        live['active_pins'] = next((p.get('pins', {}) for p in profiles['value'].get('profiles', []) if p.get('id') == active), {})
    else:
        live['profiles_error'] = profiles['error']
    repos = []
    for entry in registry['entries']:
        for field in ('upstream', 'additional_source'):
            url = entry.get(field)
            if isinstance(url, str) and url.startswith('https://github.com/'):
                repo = url.removeprefix('https://github.com/').removesuffix('.git').strip('/')
                if len(repo.split('/')) == 2 and repo not in repos:
                    repos.append(repo)
    executables = []
    for entry in registry['entries']:
        path = entry.get('executable')
        if path:
            name = Path(path).name.lower()
            executables.append({'id': entry['id'], **executable(path, name in ('llama-server.exe', 'llama-swap.exe', 'strata.exe'))})
    result = {'timestamp': dt.datetime.now().astimezone().isoformat(), 'scope': 'read-only snapshot; no inference or update',
              'startup_profile': config.get('hooks', {}).get('on_startup', {}).get('profile'),
              'live': live, 'model_count': len(models), 'models': models, 'executables': executables,
              'github': [] if args.offline else [github(repo) for repo in repos],
              'limitations': ['Profile references are filenames only; resolve wrappers and JSON manually.',
                 'Release listing is limited to five; compare PRs, commits, forks and mutable assets manually.',
                 'Executable version does not prove build flags or source checkout identity.',
                 'No checkpoint is advanced and no runtime is updated.']}
    if args.compare:
        old = json.loads(args.compare.read_text(encoding='utf-8'))
        if args.offline and old.get('github'):
            result['comparison_warning'] = 'Offline snapshot: remote data was not checked; differences are not remote changes.'
        result['changes'] = compare(old, result)
    data = json.dumps(result, ensure_ascii=False, indent=2) + '\n'
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(data, encoding='utf-8')
        print(args.output)
    else:
        sys.stdout.write(data)


if __name__ == '__main__':
    main()
