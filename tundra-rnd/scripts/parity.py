"""EXP-013: compare isolated IQ4_XS builds; emit timings only after bit parity."""
import argparse
import json
import re
import sqlite3
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

from ab_tundra import gpu_idle_check, make_clean_env, sha256_file, store
from campaign import RAW, ROOT, WORK, lease, preflight

PF = '0,2,3,4,5,6'


def bench_cells(text):
    # Pinned CASES: 35 shapes, three odd-row parity-only cases. Check every
    # timing and variant, not just the presence of the table header.
    seen = set()
    for line in text.splitlines():
        if not line.startswith('PFBENCH '):
            continue
        name, times = line.split(':', 1)
        shape, t, rows = re.fullmatch(r'PFBENCH (.+?)\s+T=(\d+) rows=(\d+)', name).groups()
        vals = re.findall(r'pf(\d+) ([\d.]+) us', times)
        key = (shape, int(t), int(rows))
        if (key in seen or int(t) not in range(1, 9) or rows not in ('1', '2', '4')
                or [p for p, _ in vals] != PF.split(',') or any(float(v) <= 0 for _, v in vals)):
            raise ValueError(f'Invalid measurement: {line}')
        seen.add(key)
    if len(seen) != 32 * 8 * 3 or len({shape for shape, _, _ in seen}) != 32:
        raise ValueError('Incomplete AD106 timing matrix')
    return len(seen)


def table_review(folder, source):
    """EXP-023: compare PF0 choices against dispatch, excluding imputed cells."""
    report = json.loads((folder / 'summary.json').read_bytes())
    log = folder / 'bench/parity.log'
    if (not report['B']['passed'] or not report['bench']['passed']
            or report['B'].get('env', {}) != report['bench'].get('env', {})
            or sha256_file(folder / 'B/parity.log') != report['B']['log_sha256']
            or report['B']['exe_sha256'] != report['bench']['exe_sha256']
            or sha256_file(log) != report['bench']['log_sha256']):
        raise ValueError('Missing parity or timing evidence')
    text = log.read_text(encoding='utf-8')
    bench_cells(text)
    patch = ROOT / 'patches/02-pr54-mmvq-l2-ad106.patch'
    changes = '\n'.join(line[1:] for line in patch.read_text().splitlines() if line.startswith('+'))
    original = subprocess.check_output(['git', '-c', f'safe.directory={source.as_posix()}', '-C', source,
                                        'show', report['base'] + ':engine/src/kernels/cuda/native_mmvq.cu'], text=True, encoding='utf-8')

    def rows(body, name, count):
        section = body.split(name + '[] = {', 1)[1].split('};', 1)[0]
        table = {}
        for line in section.splitlines():
            if line.strip().startswith('{'):
                type_id, *values = map(int, re.findall(r'\d+', line.split('//')[0]))
                if len(values) != 5 * count or not set(values) <= {0, 1, 2, 4}:
                    raise ValueError(f'Bad {name} row')
                table[type_id] = values
        return table

    # Each timing is printed to 0.1 us. Preserve the upstream unrounded decision
    # separately instead of recomputing its 3% cut from rounded output.
    proposed = text.split('// measured on this card', 1)[1].split('// variant <<', 1)[0]
    measured = set()
    for kind, width in re.findall(r'^BENCH (\S+) .*?\d+x(\d+)\s+T=', text, re.M):
        measured.add((kind, sum(int(width) >= n for n in (2048, 4096, 8192, 12288))))
    result = {'run': report['run'], 'base': report['base'], 'patch54_sha256': sha256_file(patch),
              'bench_sha256': report['bench']['log_sha256'], 'groups': {}}
    # #54 changes the dispatch key even at T=1. emit_table only covers T=2..8.
    # Keep the actual timings of BOTH choices on the same binary. A single
    # native reference isn't a distribution; don't promote these to A/B gains.
    t1 = result['q3_k_t1_us'] = {}
    for width, native, il in re.findall(
            r'^BENCH Q3_K 2560x(\d+)\s+T=1 cold\s+multi ([\d.]+) us \| il rows1 ([\d.]+) ', text, re.M):
        if int(width) < 4096:
            continue
        sample = re.findall(rf'^PFBENCH Q3_K 2560x{width}\s+T=1 rows=1:\s+pf0 ([\d.]+) us '
                            r'\(min ([\d.]+) max ([\d.]+)\)', text, re.M)
        if len(sample) != 1 or width in t1:
            raise ValueError('Ambiguous Q3_K T=1 sample')
        med, low, high = map(float, sample[0])
        if not (0 < low <= med <= high and med == float(il) and float(native) > 0):
            raise ValueError('Inconsistent Q3_K T=1 timings')
        t1[width] = {'native': float(native), 'rows1_pf0': med, 'min': low, 'max': high}
    if set(t1) != {'6144', '10240', '12288'}:
        raise ValueError('Incomplete Q3_K T=1 matrix')
    for start, count, name, section in [(2, 3, 'kIlRows_89', proposed.split('// 5-8')[0]),
                                        (5, 4, 'kIlRows58_89', proposed.split('// 5-8')[1])]:
        main = rows(original, name, count)
        pr = rows(changes, name + '_ad106', count)
        sample = rows('sample[] = {\n' + section, 'sample', count)
        if main.keys() != sample.keys() or main.keys() != pr.keys() or len(main) != 5:
            raise ValueError('Incomplete table')
        group = result['groups'][name] = {}
        for type_id, kind in [(23, 'IQ4_XS'), (12, 'Q4_K'), (13, 'Q5_K'), (14, 'Q6_K'), (11, 'Q3_K')]:
            def effective(value):
                return 2 if start == 5 and value == 4 else value
            indexes = [i for i in range(count * 5) if (kind, i % 5) in measured]
            if not indexes:
                raise ValueError('Missing measured shapes')
            picks = [effective(sample[type_id][i]) for i in indexes]
            group[kind] = {'observed': len(indexes),
                           'rows': ''.join(str(v) if i in indexes else '-' for i, v in enumerate(sample[type_id])),
                           'different_from_main': sum(v != effective(main[type_id][i]) for i, v in zip(indexes, picks)),
                           'different_from_pr54': sum(v != effective(pr[type_id][i]) for i, v in zip(indexes, picks))}
    return result


def measure(exe, folder, bench=False, env=None):
    folder.mkdir()
    args = ['--bench', '--emit-table', '--rounds', '3'] if bench else []
    args += ['--pf', PF]
    draft = folder / 'draft-costs'
    draft.mkdir()
    info = {'exe_sha256': sha256_file(exe), 'args': args, 'gpu': gpu_idle_check(), 'env': env or {}}
    with (folder / 'parity.log').open('xb') as log:
        result = subprocess.run([exe, *args], env=make_clean_env(env or {}, draft), cwd=folder,
                                stdout=log, stderr=subprocess.STDOUT, timeout=1800)
    gpu_idle_check()
    text = (folder / 'parity.log').read_text(encoding='utf-8', errors='replace')
    failures = re.findall(r'^FAIL (\S+).*? pf=(\d+):', text, re.M)
    info.update(rc=result.returncode, failures=len(failures), by_type=dict(Counter(t for t, _ in failures)),
                by_pf=dict(Counter(p for _, p in failures)), log_sha256=sha256_file(folder / 'parity.log'),
                by_t=dict(Counter(re.findall(r'^FAIL .*? T=(\d+) rows=', text, re.M))),
                passed=result.returncode == 0 and 'mmvq_il_parity: OK' in text and 'FAIL' not in text)
    if 'CUDA:' in text or sha256_file(exe) != info['exe_sha256']:
        raise RuntimeError(f'Invalid CUDA run: {folder}')
    if bench and info['passed']:
        info['cells'] = bench_cells(text)
        info['passed'] &= '// measured on this card' in text
    elif not info['passed'] and (result.returncode != 1 or not failures or text.count('FAIL ') != len(failures)
                                 or 'mmvq_il_parity: FAIL' not in text):
        raise RuntimeError(f'Incomplete parity test: {folder}')
    print(folder.name, info, flush=True)
    return info


def trace_b6(exe, out):
    """EXP-025: prove the reference and the real (unpadded) T=5 launches."""
    flags = {'STRATA_B6_MMVQ_ROWS': '1', 'STRATA_IL_PAD': '0'}
    trace = WORK / 'nsys' / f'{out.name}-exp025-unpadded'
    trace.mkdir(parents=True)
    draft = trace / 'draft-costs'
    draft.mkdir()
    nsys = Path('C:/Program Files/NVIDIA Corporation/Nsight Systems 2025.6.3/target-windows-x64/nsys.exe')
    prefix = trace / 'capture'
    env = make_clean_env(flags, draft)
    args = ['--pf', PF]
    info = {'exe_sha256': sha256_file(exe), 'args': args, 'env': flags, 'gpu': gpu_idle_check(),
            'trace': trace.relative_to(WORK).as_posix()}
    # Windows nsys can consume the child console stream. Require an independent
    # successful parity log, then prove launches under identical flags and binary.
    info['parity'] = measure(exe, out / 'unpadded', env=flags)
    if not info['parity']['passed'] or info['parity']['exe_sha256'] != info['exe_sha256']:
        return dict(info, passed=False)
    log = out / 'trace.log'
    with log.open('xb') as f:
        subprocess.run([nsys, 'profile', '--trace=cuda', '--export=sqlite', '-o', prefix, exe, *args],
                       env=env, cwd=trace, stdout=f, stderr=subprocess.STDOUT, timeout=600, check=True)
    gpu_idle_check()
    text = log.read_text(encoding='utf-8', errors='replace')
    if 'FAIL' in text or 'CUDA:' in text or sha256_file(exe) != info['exe_sha256']:
        raise ValueError('Invalid Nsight capture')
    db = prefix.with_suffix('.sqlite')
    conn = sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)
    try:
        rows = conn.execute('SELECT s.value, COUNT(*) FROM CUPTI_ACTIVITY_KIND_KERNEL k '
                            'JOIN StringIds s ON s.id=k.demangledName GROUP BY s.id').fetchall()
    finally:
        conn.close()
    def count(kernel, signature):
        return sum(n for name, n in rows if f'::{kernel}<' in name and signature in name)
    info['b6_iq4_xs'] = {str(t): count('b6_mmvq_rows_kernel', f'::IQ4XSTraits, (int){t}, (int)2>')
                         for t in range(2, 9)}
    # launch_il_one<I, NC, R, NOUT> and its five PF instantiations in native_mmvq.cu.
    variants = {2: (2, 4, 1), 3: (0, 4, 1), 4: (0, 5, 1), 5: (2, 5, 1), 6: (0, 4, 0)}
    cells = info['t5_iq4_xs'] = {}
    for r in (1, 2):
        start = f'::IlIQ4XS, (int)5, (int){r}, '
        cells[f'r{r}_pf0'] = count('native_mmvq_il_kernel', start + '(int)5>')
        for pf, (ring, blocks, exact) in variants.items():
            cells[f'r{r}_pf{pf}'] = count('native_mmvq_il_pf_kernel',
                                        start + f'(int){ring}, (int){blocks}, (bool){exact}>')
    info['padded_t5'] = sum(count('native_mmvq_il_kernel', f'::IlIQ4XS, (int)6, (int){r}, (int)5>')
                            for r in (1, 2))
    info['ad102'] = count('ad102_b6_kernel', '')
    info.update(log_sha256=sha256_file(log), sqlite_sha256=sha256_file(db),
                passed=all(info['b6_iq4_xs'].values()) and all(cells.values()) and not info['padded_t5']
                and not info['ad102'])
    return info


def spill_diff(a, b):
    """Independent diagnostic; never modifies or replaces the upstream spill gate."""
    def costs(report):
        entries = [e for e in report['entries'] if e['tu'].endswith('native_mmvq.cu')]
        # Upstream records normalized signatures only for spilling entries. Apply
        # its Windows checkout-hash normalization to all entries, including zeroes.
        def signature(e):
            return re.sub(r'(_GLOBAL__N__)[0-9a-f]{8}(?=_\d+_\w+_cu_[0-9a-f]{8})',
                          r'\g<1>00000000', e['entry_function'])
        data = {(e['sm'], signature(e)):
                (e['spill_stores_bytes'], e['spill_loads_bytes']) for e in entries}
        if not data or len(data) != len(entries):
            raise ValueError('Missing or ambiguous MMVQ spill entries')
        return data
    left, right = costs(a), costs(b)
    if left.keys() != right.keys():
        raise ValueError('Different MMVQ symbol sets')
    return {'baseline_gate': a['passed'], 'candidate_gate': b['passed'], 'entries': len(left),
            'spilling_before': sum(any(x) for x in left.values()), 'spilling_after': sum(any(x) for x in right.values()),
            'new': sum(not any(left[k]) and any(right[k]) for k in left),
            'growth': sum(any(y > x for x, y in zip(left[k], right[k])) for k in left),
            'changed': sum(left[k] != right[k] for k in left)}


def spills(short):
    dirs = [WORK / f'bin/ampere-{tag}{short}' for tag in ('', 'iq4-')]
    reports = [json.loads((d / 'spills.json').read_bytes()) for d in dirs]
    result = spill_diff(*reports)
    for label, folder, report in zip('AB', dirs, reports):
        modular = json.loads((folder / 'modular-spills.json').read_bytes())
        result[label] = {'sha256': sha256_file(folder / 'spills.json'),
                         'changed_source_blocked': sum(e.get('policy') == 'changed source or header'
                                                       for e in report['entries']),
                         'errors': len(report['errors']), 'modular_passed': modular['passed'],
                         'modular_entries': modular['entries'], 'violations': len(modular['violations'])}
    result['passed'] = (result['baseline_gate'] and result['candidate_gate'] and not result['growth']
                        and all(result[k]['modular_passed'] for k in 'AB'))
    return result


def main():
    cfg = json.loads((ROOT / 'campaign.json').read_bytes())
    short = cfg['base'][:9]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--bench', action='store_true')
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument('--spills', action='store_true', help='Compare two existing sm_86 reports only')
    mode.add_argument('--b6', action='store_true', help='Compare unset vs B6=1 on the same baseline binary')
    mode.add_argument('--trace-b6', action='store_true', help='Trace B6=1 and IL_PAD=0 on the baseline')
    mode.add_argument('--review', type=Path, help='Offline EXP-023 table review of a completed --bench run')
    args = ap.parse_args()
    if args.review:
        folder = args.review.resolve()
        if not folder.is_relative_to(RAW.resolve()):
            ap.error('Use a run directory under the evidence root')
        data = table_review(folder, WORK / f'ada-main-{short}')
        store(folder / 'table-review.json', data)
        print(json.dumps(data, indent=2))
        return 0
    if args.spills:
        delta = spills(short)
        print(json.dumps(delta, indent=2))
        return int(not delta['passed'])
    baseline = args.b6 or args.trace_b6
    out = RAW / ('EXP-025' if baseline else 'EXP-013') / str(time.time_ns())
    RAW.mkdir(parents=True, exist_ok=True)
    report = {'base': cfg['base'], 'run': out.relative_to(RAW).as_posix(),
              'common': cfg['patches'], 'candidate_patch': None if baseline else '09-iq4-xs-ada-multi.patch'}
    report['patch_sha256'] = {name: sha256_file(ROOT / 'patches' / name)
                              for name in [*cfg['patches'], report['candidate_patch']] if name}
    with lease(RAW / 'gpu.lock'):
        preflight(0)
        out.mkdir(parents=True)
        print(out, flush=True)
        if args.trace_b6:
            report['trace'] = trace_b6(WORK / f'bin/ada-{short}/mmvq_il_parity.exe', out)
            store(out / 'summary.json', report)
            print(json.dumps(report, indent=2))
            return int(not report['trace']['passed'])
        for label, tag in [('A', 'ada'), ('B', 'ada' if args.b6 else 'iq4')]:
            exe = WORK / f'bin/{tag}-{short}/mmvq_il_parity.exe'
            env = {'STRATA_B6_MMVQ_ROWS': '1'} if args.b6 and label == 'B' else {}
            report[label] = measure(exe, out / label, env=env)
            store(out / 'summary.json', report)
        if args.b6:
            report['off'] = measure(exe, out / 'off', env={'STRATA_B6_MMVQ_ROWS': '0'})
            store(out / 'summary.json', report)
            if any(report['off'][k] != report['A'][k] for k in ('exe_sha256', 'log_sha256', 'rc')):
                raise ValueError('B6=0 no longer reproduces the unset reference')
        if (report['A']['exe_sha256'] == report['B']['exe_sha256']) != args.b6:
            raise ValueError('Unexpected binary pair')
        if (not report['B']['passed'] or set(report['A']['by_type']) != {'IQ4_XS'}
                or report['A']['by_pf'] != {p: 148 for p in PF.split(',')}):
            return 1
        if args.bench:
            if sha256_file(exe) != report['B']['exe_sha256']:
                raise ValueError('Benchmark binary changed after parity')
            report['bench'] = measure(exe, out / 'bench', True, env=env)
            store(out / 'summary.json', report)
            return int(not report['bench']['passed'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
