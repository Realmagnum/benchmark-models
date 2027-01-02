"""Run the reviewed subset of campaign.json. Never execute commands from upstream."""
import argparse
import json
import os
import struct
import subprocess
import sys
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path

from ab_tundra import EXP_DIR, gpu_idle_check, sha256_file, store
from canary_quality import score_needles

ROOT = Path(__file__).resolve().parents[1]
WORK = Path('F:/tundra-work')
RAW = Path('D:/AI/evidence/benchmark-models/tundra-rnd')


@contextmanager
def lease(path):
    # OS lease is released even after a hard crash. Keep the inode for other waiters.
    with path.open('a+b') as handle:
        handle.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def recipe(job, config, source, exe, cycles):
    profile = EXP_DIR / config['profile']
    spill = job['recipe'] in ('cpu-iq', 'cpu-iq-fixed', 'pool')
    arms = {k: {'exe': str(exe), 'startup': {'engine': {'drafter': 'mtp', 'kv_format': 'int8'}}} for k in 'AB'}
    steps = [{'id': 'warmup', 'request': {'messages': [{'role': 'user', 'content':
              'Reply with the single word OK'}], 'temperature': 0, 'seed': 42, 'max_tokens': 16,
              'reasoning_effort': 'off'}, 'expected': 'OK', 'warmup': True}]
    spec = {'id': job['id'], 'base_sha': config['base'], 'base_profile': str(profile),
            'terminal': str(source / 'terminal'), 'port': 18140, 'load_timeout': 360,
            'sequence': list('ABBA' * cycles), 'arms': arms, 'steps': steps,
            'profile_sha256': sha256_file(profile), 'exe_sha256': sha256_file(exe),
            'runtime_dlls': {f.name: sha256_file(f) for f in sorted(exe.parent.glob('*.dll'))},
            'patches': {p: sha256_file(ROOT / 'patches' / p) for p in config['patches']},
            'scripts': {p: sha256_file(ROOT / 'scripts' / p) for p in
                        ('ab_tundra.py', 'campaign.py', 'canary_quality.py', 'gates.py')}}
    settings = json.loads(profile.read_text(encoding='utf-8-sig'))
    spec['scripts']['sse_capture.py'] = sha256_file(EXP_DIR.parent / 'QWEN4IQ4/sse_capture.py')
    # A same-path pack replacement invalidates same-day resume. Hash small metadata;
    # use size and nanosecond mtime for weight shards so this does not warm them.
    inputs = {}
    for arg in settings['args']:
        path = Path(arg)
        if not path.is_absolute():
            continue
        for item in sorted(path.rglob('*')) if path.is_dir() else [path]:
            if item.is_dir():
                continue
            stamp = item.stat()
            inputs[str(item)] = [stamp.st_size, stamp.st_mtime_ns,
                                 sha256_file(item) if stamp.st_size < 16 * 1024**2 else None]
    spec['model_inputs'] = inputs
    for arm in arms.values():
        arm['startup']['engine']['spec_window'] = '12' if job['recipe'] == 'recall' else '4'
    if job['recipe'] == 'vocab':
        vocab = source / 'terminal/data/draft_vocab_cyrillic.bin'
        spec['vocab_sha256'] = sha256_file(vocab)
        inputs[str(vocab)] = [vocab.stat().st_size, vocab.stat().st_mtime_ns, spec['vocab_sha256']]
        tokenizer = Path(settings['tokenizer'])
        meta = json.loads((tokenizer / 'tokenizer.json').read_text(encoding='utf-8'))
        ids = {x for x, in struct.iter_unpack('<i', vocab.read_bytes())}
        if (meta['pre'] != 'qwen4' or meta['vocab_size'] != 248320 or len(ids) != 58963 or
                len(ids) * 4 != vocab.stat().st_size or min(ids) < 0 or max(ids) >= meta['vocab_size'] or
                meta['special_ids']['tokenizer.ggml.eos_token_id'] not in ids):
            raise ValueError('Incompatible Qwen4 draft vocabulary')
        spec['profile_overrides'] = {'args_append': ['--suffix-draft', '0', '--lookup-max-t', '0']}
        arms['A']['startup']['require'] = ['drafting runs over the full head']
        arms['B']['profile_overrides'] = {'args_append': ['--mtp-draft-vocab', str(vocab)]}
        arms['B']['startup']['require'] = [f'draft head over {len(ids)} tokens as Q4_0']
        arms['B']['startup']['reject'] = ['drafting runs over the full head']
        steps.append({'id': 'math', 'expected': '3555', 'request': {'messages': [{'role': 'user',
            'content': 'Compute 137*29-418. Return only ASCII digits. No Markdown, bold or explanations.'}],
            'temperature': 0, 'seed': 42, 'max_tokens': 64, 'reasoning_effort': 'off'}})
        steps.append({'id': 'ru-json', 'json': 'records60', 'request': {'messages': [{'role': 'user',
            'content': 'Сгенерируй JSON-массив из 60 объектов. Каждый объект: id (1..60), name (строка из 3 латинских букв), score (число с одним знаком после запятой). Выведи только JSON без пояснений. Без Markdown и обратных кавычек. Первый символ [ и последний ].'}],
            'max_tokens': 4096, 'temperature': 0, 'seed': 42, 'reasoning_effort': 'off'}})
    elif spill:
        marker = 'strata ab: GATE=STRATA_CPU_IQ_ALL_EXACT1 active=1'
        spec['profile_overrides'] = {'args_replace': {'--vram-reserve-mib': '7500'},
                                     'args_append': ['--suffix-draft', '0', '--lookup-max-t', '0']}
        for arm in arms.values():
            # #55 enabled exact1 on Ada after v0.3.1. Pin the counterfactual
            # on BOTH releases, including integration controls and pool sizing.
            arm['env'] = {'STRATA_CPU_IQ_ALL_EXACT1': '0'}
            arm['startup']['budgets'] = {'vram_reserve_mib': 7500}
            arm['active'] = {'reject': [marker], 'require': ['decode expert cache hit rate:', 'CpuMoeMissPool: active']}
        if job['recipe'] == 'pool':
            arms['A']['startup']['budgets']['pool_workers'] = 5
            arms['B']['startup']['budgets']['pool_workers'] = 6
            arms['B']['profile_overrides'] = {'args_append': ['--pool-workers', '6']}
        else:
            arms['B']['env'] = {'STRATA_CPU_IQ_ALL_EXACT1': '1'}
            arms['B']['active'] = {'require': [marker, 'decode expert cache hit rate:', 'CpuMoeMissPool: active']}
            if job['recipe'] == 'cpu-iq-fixed':
                spec['profile_overrides']['args_append'].extend(['--pcie-frac', '0.25'])
                for arm in arms.values():
                    arm['startup']['budgets']['pool_workers'] = 5
                    arm['active']['fixed_pcie_frac'] = 0.25
    elif job['recipe'] == 'recall':
        marker = 'prefill gemm: W8A8 INT8 Tensor Core path active'
        arms['A']['active'] = {'require': [marker]}
        arms['B']['env'] = {'STRATA_PF_GEMM_W8A8': '0'}
        arms['B']['active'] = {'reject': [marker], 'require': ['strata serve: prompt ']}
        steps.append({'id': 'needle128', 'needles': 131072})
    else:
        raise ValueError(job['recipe'])
    if job['recipe'] == 'vocab' or spill:
        steps.append({'id': 'sequence', 'expected': ','.join(map(str, range(1, 101))), 'request': {
            'messages': [{'role': 'user', 'content': 'Print the integers 1 through 100 inclusive, separated by commas. No spaces, no Markdown, no other text.'}],
            'max_tokens': 512, 'temperature': 0, 'seed': 42, 'reasoning_effort': 'off'}})
    # Native packs size the explicit cache in *largest* blobs, then allocate
    # variable-size slots in STRP order. Verify the actual count on every arm.
    cache, slots = (2809, 3212) if spill else (7349, 8400)
    overrides = spec.setdefault('profile_overrides', {})
    overrides.setdefault('args_replace', {})['--expert-cache'] = str(cache)
    overrides.setdefault('args_append', []).extend(['--kv-resident', '16384'])
    for arm in arms.values():
        arm['startup'].setdefault('budgets', {}).update(expert_slots_all=slots, kv_resident_cells=16384)
    return spec


def compact(folder):
    """Allowlist only reproducibility metadata and metrics, never replies/log excerpts."""
    manifest = json.loads((folder / 'abba-manifest.json').read_bytes())
    summary = json.loads((folder / 'abba-summary.json').read_bytes())
    spec = manifest['spec']
    runs = summary['runs']
    if [r['arm'] for r in runs] != spec['sequence'] or not all(
            r['exe_sha256'] == spec['exe_sha256'] and r['startup']['ok'] and r['active']['ok'] for r in runs):
        raise ValueError('Run does not match the campaign manifest')
    result = {k: spec[k] for k in ('id', 'base_sha', 'patches', 'profile_sha256', 'exe_sha256', 'scripts')}
    for key in ('vocab_sha256', 'runtime_dlls'):
        if key in spec:
            result[key] = spec[key]
    exact = 'STRATA_CPU_IQ_ALL_EXACT1'
    if exact in spec['arms']['A'].get('env', {}):
        result['exact1'] = {k: spec['arms'][k]['env'][exact] for k in 'AB'}
    result.update(run=folder.relative_to(RAW).as_posix(), protocol=summary['protocol_id'],
                  started_at=manifest['started_at'], status=summary['status'],
                  gpu=manifest['gpu_initial']['gpu'], driver=manifest['gpu_initial']['driver'],
                  comparison=summary['comparison'], runs=[])
    for r in runs:
        result['runs'].append({'arm': r['arm'], 'load_s': r['cold_load_s'], 'gpu': r['gpu_telemetry'],
                               'expert_slots': r['startup']['budgets']['expert_slots_all'],
                               'kv_cells': r['startup']['budgets']['kv_resident_cells'], 'steps': r['steps']})
        if 'model_inputs' in spec:
            result['runs'][-1].update(pool_workers=r['startup']['budgets']['pool_workers'],
                                      routing=r['active'].get('routing'),
                                      spec_window=r['startup']['engine']['spec_window'])
        for i, step in enumerate(spec['steps'], 1):
            if 'needles' in step:
                path = folder / r['run_tag'] / 'bench' / f"{i:02d}-{step['id']}" / 'r1/result.json'
                raw = json.loads(path.read_bytes())
                result['runs'][-1]['recall_replay'] = score_needles(
                    raw['answer'], raw['usage']['prompt_tokens'], step['needles'], raw['finish_reason'])
    return result


def preflight(wait_idle):
    # A standalone Tundra process can own the GPU even with an empty gateway.
    # Never evict another workload to make a queued measurement start.
    deadline = time.monotonic() + wait_idle
    while True:
        try:
            if os.name == 'nt':
                names = subprocess.check_output(['tasklist', '/fo', 'csv', '/nh'], encoding='mbcs', errors='replace')
                if any(line.lower().startswith(('"nvcc.exe"', '"ptxas.exe"', '"ninja.exe"', '"cuobjdump.exe"'))
                       for line in names.splitlines()):
                    raise RuntimeError('Build or CUDA inspection in progress')
            with urllib.request.urlopen('http://127.0.0.1:9292/running', timeout=3) as response:
                if json.load(response)['running'] != []:
                    raise RuntimeError('Gateway has an active model')
            return gpu_idle_check(timeout_s=5)
        except (RuntimeError, OSError) as exc:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise RuntimeError('BLOCKED: build, gateway or GPU unavailable') from exc
            time.sleep(min(60, remaining))


def run(args, config, jobs):
    source = args.source.resolve()
    exe = args.exe.resolve()
    git = ['git', '-c', f'safe.directory={source.as_posix()}', '-C', str(source)]
    RAW.mkdir(parents=True, exist_ok=True)
    failed = False
    with lease(RAW / 'gpu.lock'):
        if args.wait_idle:
            print(f'Waiting up to {args.wait_idle}s for a free GPU', flush=True)
            preflight(args.wait_idle)
        for job in jobs:
            if not job.get('recipe'):
                continue
            if subprocess.check_output(git + ['rev-parse', 'HEAD'], text=True).strip() != config['base']:
                raise ValueError('Wrong source SHA')
            changes = subprocess.check_output(git + ['diff', 'HEAD', '--no-ext-diff'])
            expected = b''.join((ROOT / 'patches' / p).read_bytes() for p in config['patches'])
            if changes.replace(b'\r\n', b'\n') != expected.replace(b'\r\n', b'\n'):
                raise ValueError('Unexpected source diff; check campaign patches')
            spec = recipe(job, config, source, exe, args.cycles)
            day = time.strftime('%Y%m%d')
            folder = RAW / job['id'] / day
            if not args.repeat and folder.exists():
                completed = False
                changed = []
                for file in folder.glob('*/abba-summary.json'):
                    prev = json.loads((file.parent / 'abba-manifest.json').read_text(encoding='utf-8'))['spec']
                    prev.pop('out_dir', None)
                    if prev != spec and prev['base_sha'] == spec['base_sha'] and prev['sequence'] == spec['sequence']:
                        changed.append(file)
                    if prev == spec:
                        previous = compact(file.parent)
                        status = previous['status']
                        if not (file.parent / 'compact.json').exists():
                            store(file.parent / 'compact.json', previous)
                        print('Already measured:', status, file, flush=True)
                        failed |= status != 'MEASURED'
                        completed = True
                        break
                if completed:
                    continue
                if changed:
                    print('Already completed today under a different spec; review before --repeat:', *changed,
                          flush=True)
                    continue
            preflight(0)
            folder.mkdir(parents=True, exist_ok=True)
            out = folder / str(time.time_ns())
            spec['out_dir'] = str(out)
            spec_file = out.with_suffix('.json')
            store(spec_file, spec)
            print('Starting', job['id'], out, flush=True)
            result = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/ab_tundra.py'), '--spec', str(spec_file)])
            if (out / 'abba-summary.json').exists():
                store(out / 'compact.json', compact(out))
            if result.returncode == 2 and (out / 'abba-summary.json').exists():
                failed = True  # Retain this negative result and proceed to independent jobs.
            elif result.returncode:
                return result.returncode
    return 2 if failed else 0


def main():
    config = json.loads((ROOT / 'campaign.json').read_text(encoding='utf-8'))
    short = config['base'][:9]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action', choices=['plan', 'run', 'radar', 'export'])
    ap.add_argument('--run-dir', type=Path, help='export: completed campaign run under the evidence root')
    ap.add_argument('--only', choices=[j['id'] for j in config['jobs'] if j.get('recipe')])
    ap.add_argument('--source', type=Path, default=WORK / f'ada-main-{short}')
    ap.add_argument('--exe', type=Path, default=WORK / f'bin/ada-{short}/strata.exe')
    ap.add_argument('--cycles', type=int, choices=[1, 2, 3], default=2)
    ap.add_argument('--repeat', action='store_true')
    ap.add_argument('--wait-idle', type=int, default=0, metavar='SECONDS',
                    help='Bounded wait before the queue; never stop another model')
    args = ap.parse_args()
    if args.wait_idle < 0 or (args.wait_idle and args.action != 'run'):
        ap.error('--wait-idle requires run and a non-negative timeout')
    jobs = [j for j in config['jobs'] if not args.only or j['id'] == args.only]
    if args.action == 'plan':
        for job in jobs:
            print(job['id'], job.get('recipe', job.get('status', 'backlog')), job['title'])
    elif args.action == 'export':
        if not args.run_dir or not args.run_dir.resolve().is_relative_to(RAW.resolve()):
            ap.error('Supply --run-dir under the evidence root')
        folder = args.run_dir.resolve()
        store(folder / 'compact.json', compact(folder))
        print(folder / 'compact.json')
    elif args.action == 'radar':
        repo = 'alesha-pro/Tundra'
        subprocess.run(['gh', 'api', f"repos/{repo}/compare/{config['base']}...main", '--jq',
                        '{ahead_by, commits: [.commits[] | {sha, message: .commit.message}]}'], check=True)
        subprocess.run(['gh', 'api', f'repos/{repo}/issues?state=all&sort=updated&per_page=20',
                        '--jq', '.[] | [.number,.state,.title] | @tsv'], check=True)
    else:
        return run(args, config, jobs)


if __name__ == '__main__':
    sys.stdout.reconfigure(errors='backslashreplace')
    sys.exit(main())
