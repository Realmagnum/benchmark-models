"""EXP-024: replay the pinned MMVQ host lookup and upstream checks without CUDA."""
import argparse
import json
import os
import re
import subprocess
import time
from pathlib import Path

from ab_tundra import sha256_file, store
from campaign import RAW, ROOT, WORK
from parity import table_review


MODES = {
    'default': {},
    'off': {'STRATA_MMVQ_IL_89': '0'},
    '026': {'STRATA_DEFAULTS': '026'},
    'force': {'STRATA_DEFAULTS': '026', 'STRATA_MMVQ_IL_89': '1'},
    't1_off': {'STRATA_MMVQ_IL_T1': '0'},
    'override': {'STRATA_MMVQ_IL_ROWS': '11:1:2,2,2,2,2'},
}
WIDTHS = (2047, 2048, 4095, 4096, 8191, 8192, 12287, 12288, 248320)
TYPES = (11, 12, 13, 14, 23)
KEYS = (86, 861, 89, 890)


def probe_cases():
    return [(cc, q, t, w) for cc in KEYS for q in TYPES for t in range(1, 9) for w in WIDTHS]


def probe(folder, tag, body, tests):
    # Keep upstream's implementation and cached switches intact. A new process
    # per mode is necessary because both the table and env are read once.
    start = body.index('struct IlRows {')
    end = body.index('namespace {\nint il_cc()', start)
    check = tests[tests.index('const int kAda4070'):tests.index('}  // namespace\n\nint main(')]
    src = folder / f'{tag}.cpp'
    src.write_text('''#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>
#include "strata/core/sm120_series.hpp"
namespace {
''' + body[start:end] + check + '''
int main(int argc, char **argv) {
    if (argc == 1) return check_tables();
    int cc, type, t, width;
    while (std::scanf("%d%d%d%d", &cc, &type, &t, &width) == 4)
        std::printf("%d\\n", native_mmvq_il_rows_for(cc, type, t, width));
}
''', encoding='utf-8')
    subprocess.run(['cl', '/nologo', '/std:c++17', '/EHsc', '/utf-8', '/DSTRATA_RTX30_CUDA',
                    '/D_CRT_SECURE_NO_WARNINGS', '/Iengine/include', src.name], cwd=folder, check=True)
    exe = folder / f'{tag}.exe'
    cases = probe_cases()
    payload = ''.join('%d %d %d %d\n' % case for case in cases)
    result = {}
    for mode, flags in MODES.items():
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith('STRATA_')}
        env.update(flags)
        # Upstream check_tables assumes default T=1 and no explicit row override.
        if mode not in ('t1_off', 'override'):
            subprocess.run([exe], cwd=folder, env=env, check=True)
        raw = subprocess.check_output([exe, 'rows'], input=payload, text=True, cwd=folder, env=env)
        (folder / f'{tag}-{mode}.txt').write_text(raw, encoding='ascii')
        result[mode] = dict(zip(cases, map(int, raw.split()), strict=True))
    return result


def main(source):
    base = json.loads((ROOT / 'campaign.json').read_bytes())['base']
    patch = ROOT / 'patches/02-pr54-mmvq-l2-ad106.patch'
    fix = ROOT / 'patches/11-pr54-ada-t1.patch'
    folder = RAW / 'EXP-024' / str(time.time_ns())
    folder.mkdir(parents=True)
    print(folder, flush=True)
    def pinned(path):
        data = subprocess.check_output(['git', '-c', f'safe.directory={source.as_posix()}',
                                        '-C', source, 'show', f'{base}:{path}'])
        target = folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return target

    for header in ['sm120_series.hpp', 'defaults_026.hpp', 'emulate.hpp']:
        pinned('engine/include/strata/core/' + header)
    tests = pinned('engine/src/kernels/mmvq_il_parity.cpp').read_text(encoding='utf-8')
    cu = pinned('engine/src/kernels/cuda/native_mmvq.cu')
    base_rows = probe(folder, 'base', cu.read_text(encoding='utf-8'), tests)
    # git show returned LF blobs, even on a CRLF checkout.
    subprocess.run(['git', '-c', 'core.autocrlf=false', 'apply', '-'], cwd=folder,
                   input=patch.read_bytes().replace(b'\r\n', b'\n'), check=True)
    pr = cu.read_text(encoding='utf-8')
    draft = probe(folder, 'draft', pr, tests)
    if 'sms > 0 && sms <= 36' not in pr:
        raise ValueError('Unexpected #54 dispatch')
    # Apply the real follow-up to the draft, including the upstream test change.
    subprocess.run(['git', '-c', 'core.autocrlf=false', 'apply', '-'], cwd=folder,
                   input=fix.read_bytes().replace(b'\r\n', b'\n'), check=True)
    checks = (folder / 'engine/src/kernels/mmvq_il_parity.cpp').read_text(encoding='utf-8')
    fixed = probe(folder, 'alias', cu.read_text(encoding='utf-8'), checks)
    report = {'base': base, 'patch_sha256': sha256_file(patch), 'run': folder.relative_to(RAW).as_posix(),
              'fix_sha256': sha256_file(fix),
              'scope': 'host lookup only; 890 supplied explicitly', 'widths': WIDTHS,
              'types': TYPES, 'keys': KEYS, 'modes': {}}
    for mode, flags in MODES.items():
        a, b, c = base_rows[mode], draft[mode], fixed[mode]
        for key in a:
            cc, q, t, w = key
            same = a[key] if cc != 890 else a[89, q, t, w]
            if cc != 890 and b[key] != same:
                raise ValueError(f'Unexpected draft change: {mode} {key}')
            if c[key] != (same if cc == 890 and t == 1 else b[key]):
                raise ValueError(f'Unexpected alias change: {mode} {key}')
            if mode in ('026', 'off') and c[key] != same:
                raise ValueError(f'Ignored opt-out: {mode} {key}')
        def q3(data, cc):
            return [data[cc, 11, 1, w] for w in WIDTHS]
        report['modes'][mode] = {'env': flags, 'cells_per_build': len(a),
            'base_89': q3(a, 89), 'draft_890': q3(b, 890), 'alias_890': q3(c, 890),
            'alias_changes': sum(b[k] != c[k] for k in b)}
    store(folder / 'summary.json', report)
    print(json.dumps(report, indent=2))


def cost_review(host, bench):
    """Join actual host decisions to rounded PF0 measurements, never to imputed cells."""
    meta = json.loads((host / 'summary.json').read_bytes())
    sample = json.loads((bench / 'summary.json').read_bytes())
    base = meta['base']
    review = table_review(bench, WORK / f'ada-main-{base[:9]}')
    if (base != review['base'] or meta['patch_sha256'] != review['patch54_sha256'] or
            meta['fix_sha256'] != sha256_file(ROOT / 'patches/11-pr54-ada-t1.patch') or
            sample['bench']['env'] != {'STRATA_B6_MMVQ_ROWS': '1'} or sample['candidate_patch'] or
            meta['modes']['default']['env'] or meta['keys'] != list(KEYS) or
            meta['types'] != list(TYPES) or meta['widths'] != list(WIDTHS)):
        raise ValueError('Different source, mode or probe geometry')
    result = {'base': base, 'host': meta['run'], 'bench': sample['run'], 'bench_sha256': review['bench_sha256'],
              'probe_sha256': {}, 'scope': 'rounded PF0 us on one B6=1 binary, not end-to-end deltas'}
    # native_mmvq_il_rows_for buckets n_out at 2048/4096/8192/12288. Require
    # agreement of every host probe in a bucket before using it for another width.
    def bucket(width):
        return sum(width >= n for n in (2048, 4096, 8192, 12288))
    tables = []
    for tag, key in [('base', 89), ('draft', 890), ('alias', 890)]:
        path = host / f'{tag}-default.txt'
        result['probe_sha256'][tag] = sha256_file(path)
        table = {}
        for (cc, q, t, w), r in zip(probe_cases(), map(int, path.read_text().split()), strict=True):
            if cc == key and (r not in (0, 1, 2, 4) or table.setdefault((q, t, bucket(w)), r) != r):
                raise ValueError('Inconsistent dispatch within a width class')
        tables.append(table)
    types = dict(zip(('Q3_K', 'Q4_K', 'Q5_K', 'Q6_K', 'IQ4_XS'), TYPES))
    text = (bench / 'bench/parity.log').read_text(encoding='utf-8')
    rows = []
    seen = set()
    for shape, cols, *times in re.findall(
            r'^BENCH (.+?)\s+T=(\d+) cold\s+multi ([\d.]+) us \| il rows1 ([\d.]+) rows2 ([\d.]+) rows4 ([\d.]+) us$',
            text, re.M):
        t = int(cols)
        width = int(shape.rsplit('x', 1)[1])
        idx = types[shape.split()[0]], t, bucket(width)
        us = dict(zip((0, 1, 2, 4), map(float, times)))
        if (shape, t) in seen or min(us.values()) <= 0:
            raise ValueError('Duplicate or invalid native timing')
        seen.add((shape, t))
        a, b, fixed = (2 if t > 4 and d[idx] == 4 else d[idx] for d in tables)
        if fixed != (a if t == 1 else b):
            raise ValueError('Unexpected fix scope')
        if a != b:
            rows.append(dict(shape=shape, t=t, base=a, draft=b, fixed=fixed, base_us=us[a], draft_us=us[b],
                             delta_pct=round(100 * (us[b] / us[a] - 1), 2)))
    if len(seen) != 256 or len({shape for shape, _ in seen}) != 32:
        raise ValueError('Incomplete native timings')
    result.update(measured=len(seen), changed=len(rows), restored=sum(r['fixed'] == r['base'] for r in rows),
                  faster_3pct=sum(r['delta_pct'] <= -3 for r in rows),
                  slower_3pct=[r for r in rows if r['delta_pct'] >= 3])
    return result, rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, nargs='?')
    parser.add_argument('--cost', nargs=2, metavar=('HOST_RUN', 'B6_RUN'))
    args = parser.parse_args()
    if args.cost and not args.source and all(s.isdecimal() for s in args.cost):
        host = RAW / 'EXP-024' / args.cost[0]
        result, rows = cost_review(host, RAW / 'EXP-025' / args.cost[1])
        store(host / f'cost-{args.cost[1]}.json', dict(result, rows=rows))
        print(json.dumps(result, indent=2))
    elif args.source and not args.cost:
        main(args.source.resolve())
    else:
        parser.error('Supply a source tree or two numeric run IDs with --cost')
