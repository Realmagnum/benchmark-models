"""Isolated git bisect: reproduce WIN-01 or consume repeated control ABBA measurements."""
import argparse
import json
import os
import re
import subprocess
import time
from pathlib import Path

from ab_tundra import compare, store
from campaign import RAW
from radar import SOURCE


def lora(source, sha):
    # Identify the known broken source blob, not an arbitrary compile failure.
    # Treat a new implementation as unknown until its build has been checked.
    path = 'engine/src/kernels/cuda/shared_expert.cu'
    blob = subprocess.check_output(['git', '-C', source, 'rev-parse', f'{sha}:{path}'], text=True).strip()
    return {'827dd1c9cb6800870ebe5bb77682a4aed19be875': 'good',
            '7ad2dadb09d771648bff05560f2b800c2bcb8257': 'bad'}.get(blob, 'skip')


def verdict(runs, step):
    if ''.join(r['arm'] for r in runs) != 'ABBAABBA':
        return 'skip'
    if any(not r['startup']['ok'] or not r['active']['ok'] or
           len(r['steps']) != 1 or r['steps'][0]['step'] != step for r in runs):
        return 'skip'
    if any(not r['steps'][0]['total_s'] or r['steps'][0]['total_s'] < 0 for r in runs):
        return 'skip'
    result = compare(runs)[step]
    if result['status'] == 'KILL':
        return 'bad'
    # Non-significance alone does not establish a good point. Require a tight
    # noise envelope wholly below the 2% slowdown threshold.
    delta = result.get('delta_B_vs_A', {})
    if delta.get('validated') and delta.get('exact_output_parity'):
        a, b = result['A']['wall'], result['B']['wall']
        if a['med'] > 0 and b['med'] > 0 and 100 * (b['med'] / a['med'] - 1) + 2 * max(
                a['mad_pct'], b['mad_pct']) < 2:
            return 'good'
    return 'skip'


def evidence(good, step, folders):
    # The same reference binary, workload, runtime, weights and driver for all
    # pairs. A second independent series must agree before a point is accepted.
    points = {}
    reference = None
    seen = set()
    for folder in folders:
        folder = folder.resolve()
        if not folder.is_relative_to(RAW.resolve()):
            raise ValueError('Expected local raw evidence')
        m = json.loads((folder / 'abba-manifest.json').read_bytes())
        s = m['spec']
        runs = json.loads((folder / 'abba-summary.json').read_bytes())['runs']
        gpu = m['gpu_initial']
        key = [s[k] for k in ('id', 'base_sha', 'steps', 'profile_overrides', 'profile_sha256',
                                'model_inputs', 'patches', 'runtime_dlls', 'scripts', 'terminal')]
        key += [m['protocol_id'], m['arm_sha256']['A'], gpu['gpu'], gpu['driver'], m['clocks_locked_mhz'],
                s['arms']['A'], [(r['steps'][0]['payload_sha256'], r['steps'][0]['prompt_tokens'],
                                  r['steps'][0]['cached_tokens']) for r in runs]]
        if reference is None:
            reference = key
        if (key != reference or s['base_sha'] != good or s['kind'] != 'control' or
                m['started_at'] in seen or m['arm_sha256'] != s['arm_sha256'] or
                len(set(m['arm_sha256'].values())) != 2 or [r['arm'] for r in runs] != s['sequence'] or
                any(r['exe_sha256'] != m['arm_sha256'][r['arm']] for r in runs) or
                {k:v for k,v in s['arms']['A'].items() if k != 'exe'} !=
                {k:v for k,v in s['arms']['B'].items() if k != 'exe'}):
            raise ValueError('Duplicate or mismatched controls')
        seen.add(m['started_at'])
        point = points.setdefault(s['target_sha'], [])
        point.append((m['arm_sha256']['B'], verdict(runs, step)))
    return {sha: values[0][1] if len(values) >= 2 and len(set(values)) == 1 else 'skip'
            for sha, values in points.items()}


def locate(source, good, bad, classify, out):
    if not all(re.fullmatch('[a-f0-9]{40}', x) for x in (good, bad)) or good == bad:
        raise ValueError('Distinct full SHA endpoints required')
    subprocess.run(['git', '-C', source, 'merge-base', '--is-ancestor', good, bad], check=True)
    if classify(good) != 'good' or classify(bad) != 'bad':
        raise ValueError('Endpoints do not reproduce the regression')
    out.mkdir(parents=True)
    # Independent refs, index and bisect state; no checkout, builds or scripts from the range.
    scratch = out / 'git'
    subprocess.run(['git', 'init', '-q', scratch], check=True)
    objects = subprocess.check_output(['git', '-C', source, 'rev-parse', '--path-format=absolute',
                                       '--git-path', 'objects'], text=True).strip()
    env = dict(os.environ, GIT_ALTERNATE_OBJECT_DIRECTORIES=objects, LC_ALL='C')
    shallow = Path(objects).parent / 'shallow'
    if shallow.exists():
        (scratch / '.git/shallow').write_bytes(shallow.read_bytes())

    def git(*args):
        return subprocess.check_output(['git', '-C', scratch, *args], env=env).decode('utf-8', 'replace').strip()
    git('update-ref', 'HEAD', bad)
    text = git('bisect', 'start', '--no-checkout', bad, good)
    result = {'good': good, 'bad': bad, 'points': [], 'run': out.relative_to(RAW).as_posix()}
    while True:
        match = re.search(r'^([0-9a-f]{40}) is the first bad commit', text, re.M)
        if match:
            result.update(status='LOCATED', first_bad=match[1])
            break
        sha = git('rev-parse', 'BISECT_HEAD')
        if sha in (good, bad) or any(x['sha'] == sha for x in result['points']):
            raise ValueError('Bisect made no progress')
        state = classify(sha)
        result['points'].append({'sha': sha, 'state': state})
        if state not in ('good', 'bad'):
            result.update(status='NEEDS_CONTROL', next_sha=sha)
            break
        text = git('bisect', state, sha)
    (out / 'bisect.log').write_text(git('bisect', 'log'), encoding='utf-8')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('good')
    parser.add_argument('bad')
    parser.add_argument('--series', nargs='+', type=Path, help='Repeated control directories instead of WIN-01')
    args = parser.parse_args()
    if args.series:
        points = evidence(args.good, 'sequence', args.series)
        def classify(sha):
            return 'good' if sha == args.good else points.get(sha, 'skip')
    else:
        def classify(sha):
            return lora(SOURCE, sha)
    out = RAW / 'regressions' / str(time.time_ns())
    data = locate(SOURCE, args.good, args.bad, classify, out)
    data['probe'] = 'sequence total_s' if args.series else 'WIN-01 shared_expert.cu blob identity only'
    if args.series:
        data['series'] = [p.resolve().relative_to(RAW.resolve()).as_posix() for p in args.series]
    store(out / 'summary.json', data)
    print(json.dumps(data, indent=2))


if __name__ == '__main__':
    main()
