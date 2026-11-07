"""Summarize completed Unsloth optimisation arms from persisted request results."""
import hashlib
import json
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
summary = {'root':str(root), 'screens':{}, 'finals':[]}
for family in ('draft','ram','tuning','extra','crosscheck','flag-retry','mtp-head-alias'):
    runs = sorted(root.glob('unsloth-'+family+'-*'))
    rows = []
    if runs:
        for arm in sorted(p for p in runs[-1].iterdir() if p.is_dir()):
            cfg_path = arm / 'config.json'
            if not cfg_path.exists():
                continue
            cfg = json.loads(cfg_path.read_text())
            row = {'arm':arm.name, 'evidence':str(arm), 'config_sha256':hashlib.sha256(cfg_path.read_bytes()).hexdigest(),
                   'results':[]}
            for result_path in sorted(arm.glob('[0-9].json')):
                data = json.loads(result_path.read_text())
                row['results'].append({'case':data['case'], 'usage':data['usage'], 'timings':data['timings'],
                                       'engine':data['engine'], 'finish':data['finish'], 'elapsed':data['elapsed']})
            error = arm / 'error.txt'
            if error.exists():
                row['error'] = error.read_text()
            rows.append(row)
    summary['screens'][family] = rows
for family in ('final','combined','fastest'):
    runs = sorted(root.glob('unsloth-'+family+'-*'))
    if not runs:
        continue
    for arm in sorted(p for p in runs[-1].iterdir() if p.is_dir()):
        for result_path in sorted(arm.glob('[0-9].json')):
            data = json.loads(result_path.read_text())
            summary['finals'].append({'arm':arm.name, 'evidence':str(result_path), **data})
path = root/'unsloth-optimisation-summary.json'
path.write_text(json.dumps(summary,indent=2), encoding='utf-8')
print('Saved',path)
for family, rows in summary['screens'].items():
    print(family, len(rows), 'started', sum(bool(row['results']) for row in rows),'measured',
          sum('error' in row for row in rows),'errors')
for row in summary['finals']:
    if row['case'].startswith('250k-code'):
        print(row['arm'],row['timings']['prompt_per_second'],row['timings']['predicted_per_second'],row['elapsed'])
