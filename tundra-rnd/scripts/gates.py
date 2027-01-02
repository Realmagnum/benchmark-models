"""Evidence gates shared by live runs and offline replay. No GPU dependencies."""
import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from canary_quality import score_needles, tail_cycle, unique_keys


def path_gate(log, rules, manifest=None):
    """Positive execution evidence only. A requested flag isn't an active path."""
    missing = [s for s in rules.get('require', []) if s not in log]
    rejected = [s for s in rules.get('reject', []) if s in log]
    for section in ('engine', 'budgets'):
        for key, value in rules.get(section, {}).items():
            if (manifest or {}).get(section, {}).get(key) != value:
                missing.append(f'{section}/{key}={value}')
    entries = {(p['area'], p['name']): p for p in (manifest or {}).get('paths', [])}
    for area, name in rules.get('selected', []):
        if entries.get((area, name), {}).get('selected') is not True:
            missing.append(f'{area}/{name}')
    return {'ok': not (missing or rejected), 'missing': missing, 'rejected': rejected}


def check_path(bench, rules):
    log = (bench / 'engine.log').read_text(encoding='utf-8', errors='replace')
    path = bench / 'engine-manifest.json'
    manifest = json.loads(path.read_text(encoding='utf-8')) if path.exists() else None
    gate = path_gate(log, rules, manifest)
    gate['routing'] = routing(log)
    if 'fixed_pcie_frac' in rules:
        share = rules['fixed_pcie_frac']
        counters = gate['routing']
        plans = re.findall(r'CpuMoeMissPool: active .*?pcie_frac=([\d.]+), calib=(\w+); ([^)]+)\)', log)
        if (plans != [(f'{share:.2f}', 'off', 'explicit --pcie-frac')] or not counters or
                counters['calibrated_pcie_frac'] is not None or not counters['direct'] or
                counters['lookups'] <= counters['hits']):
            raise ValueError('INVALID_TARGET_INACTIVE: fixed hybrid routing not established')
        counters.update(fixed_pcie_frac=share, calibration=False)
    if manifest:
        gate['budgets'] = manifest.get('budgets', {})
        gate['engine'] = manifest.get('engine', {})
    if not gate['ok']:
        raise ValueError(f'INVALID_TARGET_INACTIVE: {gate}')
    return gate


def routing(log):
    """Last reported routing window. Cache hit rate omits direct GPU reads."""
    windows = re.findall(r'decode expert cache hit rate: [\d.]+% \((\d+) hits / (\d+) lookups\); '
                         r'(\d+) more read by the GPU .*?of all (\d+) routed\)', log)
    if not windows:
        return None
    hits, lookups, direct, total = map(int, windows[-1])
    if not 0 <= hits <= lookups or not total or lookups + direct != total:
        raise ValueError('Inconsistent expert counters')
    calibration = re.findall(r'CpuMoeMissPool: CPU pool takes ([\d.]+) us/expert .*?-> pcie_frac ([\d.]+)', log)
    return {'hits': hits, 'lookups': lookups, 'direct': direct, 'routed': total,
            'direct_pct': round(100 * direct / total, 2),
            'calibrated_pcie_frac': float(calibration[-1][1]) if calibration else None}


def residency(log):
    """Offline EXP-018: extract only numeric allocation facts from one engine startup."""
    def one(pattern):
        matches = re.findall(pattern, log, re.M)
        if len(matches) != 1:
            raise ValueError(f'Expected one startup record for {pattern}, got {len(matches)}')
        return matches[0]
    resident, context = one(r'auto KV-spill: --kv-resident (\d+) of (\d+) cells')
    kv, token_bytes, kv_bytes = one(r'target KV format=(\w+) bytes_per_token=(\d+) gpu_buffer_bytes=(\d+)')
    free, reserve, draft, later, estimate = one(
        r'expert cache auto: ([\d.]+) GiB free, (\d+) MiB reserved \(\+(\d+) MiB for the draft head, '
        r'\+(\d+) MiB for what is allocated after the cache\) -> (\d+) slots')
    slots, gib = one(r'expert cache (\d+) slots, ([\d.]+) GiB of VRAM')
    loaded, size = one(r'^startup queued=0 blocked=(\d+) bytes=(\d+) ')
    if loaded != slots or not int(slots) or abs(float(gib) - int(size) / 2**30) > 0.005:
        raise ValueError('Startup bytes and announced expert cache disagree')
    return {'kv': kv, 'context': int(context), 'resident_cells': int(resident),
            'kv_bytes_per_token': int(token_bytes), 'gpu_kv_bytes': int(kv_bytes),
            'free_gib': float(free), 'reserve_mib': int(reserve), 'draft_mib': int(draft),
            'later_mib': int(later), 'estimated_slots': int(estimate), 'slots': int(slots),
            'startup_bytes': int(size), 'mean_kib_per_slot': round(int(size) / int(slots) / 1024, 2)}


def issue79(root):
    refs = ['37062236/0-2-2.log', '37062172/0-3-0.log', '37062861/0-3-0.old.pack.log',
            '37062683/0-3-0_cpuExperts.log']
    runs = []
    for ref in refs:
        data = (root / Path(ref).name).read_bytes()
        runs.append({'attachment': ref, 'sha256': hashlib.sha256(data).hexdigest(),
                     **residency(data.decode('utf-8-sig', errors='replace'))})
    return {'issue': 'https://github.com/alesha-pro/Tundra/issues/79',
            'attachment_base': 'https://github.com/user-attachments/files/', 'runs': runs}


def quality(res, step):
    text = res.get('answer') or ''
    finish = res.get('finish_reason')
    cycle = tail_cycle(text)
    ok = (bool(text.strip() or res.get('tool_calls')) and not cycle and finish != 'length'
          and finish == step.get('finish', 'stop'))
    out = {'cycle': cycle}
    if 'needles' in step:
        out.update(score_needles(text, (res.get('usage') or {}).get('prompt_tokens'), step['needles'], finish))
        ok = ok and out['recall_passed']
    if 'expected' in step:
        ok = ok and text.strip() == step['expected']
    if step.get('json'):
        if step['json'] not in (True, 'records60'):
            raise ValueError(f"Unknown JSON validator: {step['json']}")
        try:
            def reject_constant(token):
                raise ValueError(f'Invalid JSON number: {token}')
            value = json.loads(text, object_pairs_hook=unique_keys, parse_constant=reject_constant)
            if step['json'] == 'records60':
                ok = ok and isinstance(value, list) and len(value) == 60 and all(
                    isinstance(row, dict) and set(row) == {'id', 'name', 'score'} and
                    type(row['id']) is int and row['id'] == i and
                    re.fullmatch('[a-zA-Z]{3}', str(row.get('name', ''))) and
                    re.fullmatch(r'-?\d+\.\d', str(row.get('score', ''))) and
                    isinstance(row.get('score'), float) for i, row in enumerate(value, 1))
        except ValueError:
            ok = False
    out['passed'] = bool(ok)
    out['validated'] = 'expected' in step or 'needles' in step or bool(step.get('json'))
    return out


def audit(root):
    counts = Counter()
    cycles, inactive = [], []
    for path in sorted(root.glob('**/engine.log')):
        log = path.read_text(encoding='utf-8', errors='replace')
        counts['logs'] += 1
        counts['mtp_full_head_warning'] += '--mtp-q4 head/all has no effect' in log
        if 'STRATA_ADAPT_FETCH is off (the resident RAM mode)' in log:
            inactive.append(path.relative_to(root).as_posix())
    for path in sorted(root.glob('**/result.json')):
        result = json.loads(path.read_text(encoding='utf-8-sig'))
        counts['responses'] += 1
        counts[result.get('finish_reason') or 'unknown'] += 1
        text = result.get('answer') or ''
        cycle = tail_cycle(text)
        if cycle:
            cycles.append({'source': path.relative_to(root).as_posix(), **cycle,
                           'answer_sha256': hashlib.sha256(text.encode()).hexdigest()})
    if not counts['responses'] or not counts['logs']:
        raise ValueError('Missing raw evidence')
    return {'counts': dict(counts), 'inactive_fetch': inactive, 'cycles': cycles}


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description='Offline replay; never exports response text')
    ap.add_argument('root', type=Path)
    ap.add_argument('--issue79', action='store_true', help='Read the four public RTX 3060 logs')
    ap.add_argument('--out', type=Path)
    args = ap.parse_args()
    data = json.dumps(issue79(args.root) if args.issue79 else audit(args.root), indent=2) + '\n'
    if args.out:
        with args.out.open('x', encoding='utf-8') as f:
            f.write(data)
    print(data)
