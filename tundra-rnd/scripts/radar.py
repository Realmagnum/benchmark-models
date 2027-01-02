"""One read-only upstream observation. Only local evidence is updated."""
import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from ab_tundra import store
from campaign import RAW, ROOT, lease
from upstream import inspect, latest

SOURCE = Path('D:/!Projects/Tundra')
STATE = RAW / 'radar'


def discussions():
    # Keep identifiers, state and timestamps, never instructions or issue bodies.
    pages = json.loads(subprocess.check_output(['gh', 'api', '--paginate', '--slurp',
        'repos/alesha-pro/Tundra/issues?state=all&sort=updated&per_page=100'],
        timeout=120))
    items = {str(r['number']): {**{k: r[k] for k in ('number', 'state', 'updated_at', 'comments')},
             'pr': 'pull_request' in r, 'draft': r.get('draft'),
             'merged': r.get('pull_request', {}).get('merged_at')} for page in pages for r in page}
    if not items or len(items) != sum(map(len, pages)):
        raise ValueError('Missing or inconsistent discussion pages')
    pulls = json.loads(subprocess.check_output(['gh', 'api', '--paginate', '--slurp',
        'repos/alesha-pro/Tundra/pulls?state=open&per_page=100'], timeout=120))
    for page in pulls:
        for pr in page:
            items[str(pr['number'])]['head'] = pr['head']['sha']
    return items


def priorities(config, impact, topics, changed):
    queue = []
    for job in config['jobs']:
        key = job['id']
        areas = [k for k, v in impact['watch'].items() if key in v['review']]
        refs = [n for n, ids in config['topics'].items() if key in ids and n in topics]
        updates = [n for n in refs if n in changed]
        merged = [n for n in refs if topics[n]['merged']]
        verdict = job.get('status')
        if merged:
            state = 'VERIFY_MERGE'
        elif areas or updates:
            state = {'KILL': 'REOPEN_CANDIDATE', 'BLOCKED': 'CHECK_BLOCKER'}.get(
                verdict, 'NEEDS_REVALIDATION' if verdict else 'REVIEW')
        elif impact['other_engine_paths']:
            state = 'UNCLASSIFIED'
        else:
            state = 'NO_MATCH' if impact['head'] != impact['base'] else 'CURRENT'
        queue.append({'id': key, 'verdict': verdict, 'freshness': state, 'areas': areas,
                      'updates': updates, 'merged': merged, 'recipe': job.get('recipe')})
    return sorted(queue, key=lambda x: (not x['merged'], not x['updates'], not x['areas'],
                                         not x['recipe'], x['id']))


def observe(source, config, head, topics, now):
    path = STATE / 'latest.json'
    prev = json.loads(path.read_bytes()) if path.exists() else {}
    impact = inspect(source, head, config)
    folder = STATE / config['base'] / head
    folder.mkdir(parents=True, exist_ok=True)
    store(folder / 'impact.json', impact)
    old = prev.get('topics', {})
    changed = sorted((n for n, item in topics.items() if old and any(
        item.get(k) != old.get(n, {}).get(k) for k in item if k != 'head' or 'head' in old.get(n, {}))), key=int)
    # Retain unreviewed PR activity even if a subsequent poll is quiet.
    pending = set(prev.get('pending', [])) | set(changed)
    pending = sorted(pending, key=int)
    queue = priorities(config, impact, topics, pending)
    digest = hashlib.sha256(json.dumps([config, impact, topics], sort_keys=True).encode()).hexdigest()
    record = {'checked_utc': now, 'base': config['base'], 'head': head, 'digest': digest,
              'config_sha256': hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest(),
              'topics': topics, 'pending': pending, 'queue': queue, 'impact': impact}
    updated = digest != prev.get('digest')
    if updated:
        store(folder / f'observation-{digest}.json', record)
    store(path, record)
    return {'changed': updated, 'head': head, 'base': config['base'], 'files': impact['files'],
            'discussions': len(topics), 'updates': changed, 'pending': pending,
            'review': [x['id'] for x in queue if x['areas'] or x['updates'] or x['merged']],
            'patch_attention': [p for p, r in impact['patches'].items() if r['overlap'] or r['check'] != 'applies'],
            'other_engine_paths': impact['other_engine_paths'], 'digest': digest}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ack', help='Acknowledge discussion updates for this exact digest after review')
    args = parser.parse_args()
    STATE.mkdir(parents=True, exist_ok=True)
    with lease(STATE / 'radar.lock'):
        now = datetime.now(timezone.utc).isoformat()
        if args.ack:
            path = STATE / 'latest.json'
            current = json.loads(path.read_bytes())
            if args.ack != current['digest']:
                parser.error('Stale observation; review latest.json')
            current['pending'] = []
            current['ack_utc'] = now
            current['queue'] = priorities(json.loads((ROOT / 'campaign.json').read_bytes()),
                                          current['impact'], current['topics'], [])
            store(path, current)
            return
        try:
            report = observe(SOURCE, json.loads((ROOT / 'campaign.json').read_bytes()),
                             latest(SOURCE), discussions(), now)
        except Exception as exc:
            store(STATE / 'health.json', {'checked_utc': now, 'status': 'BLOCKED', 'error': type(exc).__name__})
            raise
        store(STATE / 'health.json', {'checked_utc': now, 'status': 'OK', **report})
        print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
