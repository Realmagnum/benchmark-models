"""Collect timings, real launch settings and copy correctness from Unsloth screens."""
import json
import pathlib
import re
import sys

run = pathlib.Path(sys.argv[1])
for arm in sorted(run.iterdir()):
    if not arm.is_dir():
        continue
    engine_log = arm / 'engine.log'
    log = engine_log.read_text(encoding='utf-8', errors='replace') if engine_log.exists() else ''
    for result in sorted(arm.glob('[01].json')):
        row = json.loads(result.read_text())
        data = result.with_suffix('.sse').read_bytes().splitlines()
        answer = ''.join(choice.get('delta', {}).get('content') or ''
                         for line in data if line.startswith(b'data: ') and line[6:].strip() != b'[DONE]'
                         for choice in json.loads(line[6:]).get('choices', []))
        pairs = re.findall(r'^item_(\d{4}) = (\d+)$', answer, re.M)
        prefix = 0
        for index, pair in enumerate(pairs):
            if pair != (f'{index:04d}', str(index * 17)):
                break
            prefix += 1
        engine, timing, usage = row['engine'], row['timings'], row['usage']
        print(json.dumps(dict(arm=arm.name, case=row['case'], finish=row['finish'],
                              input=usage['prompt_tokens'], output=usage['completion_tokens'],
                              reused=timing.get('cache_n'), pp=timing.get('prompt_per_second'),
                              tg=timing.get('predicted_per_second'), elapsed=row['elapsed'],
                              draft=engine.get('drafting'), spec=engine.get('spec'),
                              mtp_max=engine.get('mtp_max'), suffix=engine.get('lookup'),
                              draft_n=timing.get('draft_n'), accepted=timing.get('draft_n_accepted'),
                              copy_prefix_lines=prefix if 'copy' in row['case'] else None,
                              expert_cache_mib=engine.get('expert_cache_mib'),
                              arena_mib=engine.get('arena_mib'))))
    if (arm / 'error.txt').exists():
        print(json.dumps(dict(arm=arm.name, error=(arm / 'error.txt').read_text())))
