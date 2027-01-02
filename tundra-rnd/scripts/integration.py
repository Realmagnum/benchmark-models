"""Stage a reviewed release beside the frozen lab; run one guarded integration step."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from ab_tundra import make_clean_env, sha256_file, store
from campaign import RAW, ROOT, WORK, compact, lease, preflight, recipe
from parity import measure, spill_diff
from radar import SOURCE, STATE
from regression import evidence, locate, verdict

CPU = ('nv_defaults_test', 'adapt_fetch_default_test', 'rtx30_switch_test', 'rtx30_firstuse_test')
ADA = ('strata', 'mmvq_il_parity', *CPU)
CUDA = Path('C:/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.8/bin/cuobjdump.exe')
PARITY_MODES = {'unset': {}, 'off': {'STRATA_B6_MMVQ_ROWS': '0'}, 'b6': {'STRATA_B6_MMVQ_ROWS': '1'},
                'unpadded': {'STRATA_B6_MMVQ_ROWS': '1', 'STRATA_IL_PAD': '0'}}


def parity_comparison(reference, candidate):
    """Diagnose the standalone reference failure without waiving release parity."""
    if any(len({arm[k]['exe_sha256'] for k in PARITY_MODES}) != 1 for arm in (reference, candidate)):
        raise ValueError('Parity binary changed between modes')
    matches = {}
    for mode, flags in PARITY_MODES.items():
        old, new = reference[mode], candidate[mode]
        if (old['env'] != flags or new['env'] != flags or old['args'] != new['args'] or
                any(old['gpu'][k] != new['gpu'][k] for k in ('gpu', 'driver'))):
            raise ValueError('Mismatched parity controls')
        matches[mode] = all(old[k] == new[k] for k in ('passed', 'rc', 'log_sha256'))
    return {'matches_reference': matches, 'passed': all(candidate[k]['passed'] for k in PARITY_MODES)}


def tree(config, create=False):
    sha = config['base']
    path = WORK / f'ada-main-{sha[:9]}'
    git = ['git', '-c', f'safe.directory={path.as_posix()}', '-C', path]
    patches = [ROOT / 'patches' / p for p in config['patches']]
    if create and not path.exists():
        subprocess.run(['git', '-C', SOURCE, 'worktree', 'add', '--detach', path, sha], check=True)
        if patches:
            subprocess.run([*git, 'apply', *patches], check=True)
    if (subprocess.check_output([*git, 'rev-parse', 'HEAD'], text=True).strip() != sha or
            subprocess.check_output([*git, 'diff', 'HEAD', '--no-ext-diff']).replace(b'\r\n', b'\n') !=
            b''.join(p.read_bytes() for p in patches).replace(b'\r\n', b'\n') or
            subprocess.check_output([*git, 'ls-files', '-o', '--exclude-standard'])):
        raise ValueError(f'Unexpected integration sources: {path}')
    return path


def build_folder(short, ampere, build):
    name = f'build-86-{short}' if ampere else f'build-ada-{short}'
    roots = (Path('C:/tundra-work'), WORK)
    existing = [root / name for root in roots if (root / name).exists()]
    if existing:
        if len(existing) != 1 or build:
            raise ValueError(f'Review existing build before retry: {existing}')
        return existing[0]
    if not build:
        raise FileNotFoundError(name)
    required = (24 if ampere else 12) * 2**30
    for root in roots:
        if shutil.disk_usage(root if root.exists() else root.anchor).free >= required:
            root.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(root).free >= required:
                return root / name
    raise RuntimeError('Insufficient space for isolated build')


def archive(config, target, out, ampere, build):
    source = tree(target, create=build)
    short = target['base'][:9]
    arch = 'ampere' if ampere else 'ada'
    folder = build_folder(short, ampere, build)
    dest = WORK / 'bin' / f'{arch}-{short}'
    if dest.exists():
        raise ValueError('Archive exists; check provenance before reusing it')
    if build:
        print('Build directory:', folder, flush=True)
        cmd = ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ROOT / 'scripts/build_tundra.ps1',
               '-SourceDir', source, '-BuildDir', folder, '-Targets',
               'SpillGate,ModularSpillGate' if ampere else ','.join(ADA)]
        if ampere:
            cmd += ['-Preset', 'ampere-first']
        with (out / f'{arch}-build-{time.time_ns()}.log').open('xb') as log:
            subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True)
    cache = (folder / 'CMakeCache.txt').read_text(encoding='utf-8')
    if (f'CMAKE_HOME_DIRECTORY:INTERNAL={source.as_posix()}/engine' not in cache or
            not re.search(r'CMAKE_CUDA_ARCHITECTURES:\w+=' + ('86' if ampere else '89') + r'-real$', cache, re.M)):
        raise ValueError('Build directory does not match the source or architecture')
    files = [folder / 'CMakeCache.txt', folder / 'build.ninja']
    binaries = [p for p in folder.rglob('*.exe') if 'CMakeFiles' not in p.parts]
    if len({p.name for p in binaries}) != len(binaries):
        raise ValueError('Executable name collision')
    report = {'base': target['base'], 'arch': arch, 'patches': {p: sha256_file(ROOT / 'patches' / p)
                                                              for p in target['patches']}}
    if ampere:
        spills = json.loads((folder / 'spills.json').read_bytes())
        modular = json.loads((folder / 'modular-spills.json').read_bytes())
        if (not spills['passed'] or spills['errors'] or not modular['passed'] or modular['violations'] or
                modular['errors'] or not modular['entries'] or not modular['objects'] or not spills['objects'] or
                {e['sm'] for e in spills['entries']} != {'sm_86'} or not spills['products'] or
                any(n <= 0 for n in spills['products'].values()) or
                not {Path(p).name for p in spills['products']} <= {p.name for p in binaries}):
            raise ValueError('Spill gates or product coverage failed')
        ref = WORK / 'bin' / ('ampere-' + config['base'][:9]) / 'spills.json'
        report['mmvq'] = spill_diff(json.loads(ref.read_bytes()), spills)
        report['spillgate'] = {k: spills[k] for k in ('passed', 'strict_passed', 'policy', 'objects',
                                                        'byte_changes', 'byte_growth')}
        report['spillgate'].update(entries=len(spills['entries']), products=len(spills['products']),
            spilling=sum(bool(e['spill_stores_bytes'] or e['spill_loads_bytes']) for e in spills['entries']),
            modular_passed=modular['passed'], modular_objects=modular['objects'], modular_entries=modular['entries'],
            violations=len(modular['violations']))
        files.extend(folder.glob('*spills*'))
    else:
        if {p.stem for p in binaries} != set(ADA):
            raise ValueError('Missing or unexpected Ada product')
        files.extend((WORK / 'bin' / ('ada-' + config['base'][:9])).glob('*.dll'))
    staging = dest.with_name(dest.name + '-' + str(time.time_ns()))
    staging.mkdir()
    hashes = {}
    for f in [*files, *binaries]:
        copy = Path(shutil.copy2(f, staging))
        hashes[f.name] = sha256_file(copy)
        if hashes[f.name] != sha256_file(f):
            raise ValueError('Archive copy mismatch')
    env = dict(os.environ, TEMP=str(WORK / 'tmp'), TMP=str(WORK / 'tmp'))
    if not ampere:
        for name in CPU:
            subprocess.run([staging / (name + '.exe')], cwd=staging, env=make_clean_env({}, staging), check=True)
        report['cpu_passed'] = list(CPU)
    subprocess.run([sys.executable, '-B', source / 'tools/check_no_mmq.py', '--cuobjdump', CUDA,
                    *[staging / p.name for p in binaries]], env=env, check=True)
    tree(target)
    report.update(no_mmq_clean=len(binaries), sha256=hashes)
    store(staging / 'verified.json', report)
    staging.rename(dest)
    store(out / f'{arch}.json', report)
    return report


def verified(out, target, arch):
    report = json.loads((out / f'{arch}.json').read_bytes())
    root = WORK / 'bin' / f"{arch}-{target['base'][:9]}"
    if (report['base'] != target['base'] or report['arch'] != arch or
            report['patches'] != {p: sha256_file(ROOT / 'patches' / p) for p in target['patches']} or
            report != json.loads((root / 'verified.json').read_bytes()) or
            any(sha256_file(root / k) != v for k, v in report['sha256'].items())):
        raise ValueError('Integration archive changed')
    return root


def next_action(out, cfg, target, jobs):
    """Resume completed stages, stopping on invalid data instead of retrying forever."""
    for arch in ('ada', 'ampere'):
        if not (out / f'{arch}.json').exists():
            return arch
        verified(out, target, arch)
    if not (out / 'parity.json').exists():
        return 'parity'
    if not json.loads((out / 'parity.json').read_bytes())['passed']:
        return 'BLOCKED_PARITY'
    controls, done = [], set()
    for f in sorted(out.glob('*/compact.json')):
        result = json.loads(f.read_bytes())
        if 'assessment' in result:
            if result['base'] != cfg['base'] or result['head'] != target['base']:
                raise ValueError('Wrong control pair')
            controls.append(f.parent)
        elif result['base_sha'] == target['base']:
            done.add(result['id'])
    if len(controls) < 2:
        return 'control'
    points = evidence(cfg['base'], 'sequence', controls)
    if points[target['base']] == 'skip':
        return 'REVIEW_CONTROLS'
    if points[target['base']] == 'bad':
        if not (out / 'regression.json').exists():
            def classify(sha):
                return 'good' if sha == cfg['base'] else points.get(sha, 'skip')
            result = locate(SOURCE, cfg['base'], target['base'], classify, out / f'bisect-{time.time_ns()}')
            store(out / 'regression.json', result)
        return 'REVIEW_REGRESSION'
    return next((job['id'] for job in jobs if job['recipe'] and job['areas'] and job['id'] not in done),
                'REVIEW_RESULTS')


def control_spec(config, target, new):
    job = next(j for j in config['jobs'] if j['id'] == 'EXP-012')
    old = WORK / 'bin' / ('ada-' + config['base'][:9]) / 'strata.exe'
    spec = recipe(job, config, tree(config), old, 2)
    if spec['arms']['A'].get('env', {}).get('STRATA_CPU_IQ_ALL_EXACT1') != '0':
        raise ValueError('Control must disable exact1 explicitly on both releases')
    # Keep one pinned terminal and one identical profile, varying only the engine binary.
    spec['arms']['B'] = {**spec['arms']['A'], 'exe': str(new / 'strata.exe')}
    spec['kind'] = 'control'
    spec['target_sha'] = target['base']
    spec['target_patches'] = {p: sha256_file(ROOT / 'patches' / p) for p in target['patches']}
    spec['arm_sha256'] = {'A': spec.pop('exe_sha256'), 'B': sha256_file(new / 'strata.exe')}
    if len(set(spec['arm_sha256'].values())) != 2:
        raise ValueError('Identical control binaries: check release provenance')
    spec['scripts']['integration.py'] = sha256_file(Path(__file__))
    if spec['runtime_dlls'] != {p.name: sha256_file(p) for p in new.glob('*.dll')}:
        raise ValueError('Runtime changed between releases')
    return spec


def gpu_step(config, target, out, action):
    tree(target)
    new = verified(out, target, 'ada')
    verified(out, target, 'ampere')
    if action == 'parity':
        run = out / str(time.time_ns())
        run.mkdir()
        old = WORK / 'bin' / ('ada-' + config['base'][:9])
        report = {'base': config['base'], 'target': target['base'], 'run': run.relative_to(RAW).as_posix(),
                  'reference': {}}
        for folder, dest, prefix in [(old, report['reference'], 'base-'), (new, report, '')]:
            for name, env in PARITY_MODES.items():
                dest[name] = measure(folder / 'mmvq_il_parity.exe', run / (prefix + name), env=env)
                store(run / 'parity.json', report)
        report.update(parity_comparison(report['reference'], report))
        store(run / 'parity.json', report)
        store(out / 'parity.json', report)
        return report
    parity = json.loads((out / 'parity.json').read_bytes())
    if (not parity['passed'] or parity['target'] != target['base'] or parity['base'] != config['base'] or
            not parity_comparison(parity['reference'], parity)['passed'] or
            parity['unset']['exe_sha256'] != sha256_file(new / 'mmvq_il_parity.exe')):
        raise ValueError('Release parity not established')
    if time.localtime().tm_hour >= 23:
        raise RuntimeError('Insufficient same-day window')
    if action == 'control':
        spec = control_spec(config, target, new)
    else:
        spec = recipe(next(j for j in config['jobs'] if j['id'] == action), target, tree(target),
                      new / 'strata.exe', 2)
    run = out / str(time.time_ns())
    spec['out_dir'] = str(run)
    store(run.with_suffix('.json'), spec)
    rc = subprocess.run([sys.executable, '-B', ROOT / 'scripts/ab_tundra.py', '--spec', run.with_suffix('.json')])
    if rc.returncode not in (0, 2):
        rc.check_returncode()
    if action == 'control':
        summary = json.loads((run / 'abba-summary.json').read_bytes())
        result = {'base': config['base'], 'head': target['base'], 'run': run.relative_to(RAW).as_posix(),
                  'assessment': verdict(summary['runs'], 'sequence'), 'comparison': summary['comparison']}
    else:
        result = compact(run)
    store(run / 'compact.json', result)
    return result


def target_config(cfg, impact, sha):
    if impact['head'] != sha or impact['base'] != cfg['base']:
        raise ValueError('Wrong radar snapshot')
    patches = []
    for name in cfg['patches']:
        info = impact['patches'][name]
        data = (ROOT / 'patches' / name).read_bytes().replace(b'\r\n', b'\n')
        if info['sha256_lf'] != hashlib.sha256(data).hexdigest():
            raise ValueError(f'Patch changed since radar: {name}')
        if info['check'] == 'applies':
            patches.append(name)
        elif name == '07-wide-lora-scope.patch' and info['check'] == 'reverse-applies':
            # Reverse applicability alone does not establish identical LoRA code.
            path = 'engine/src/kernels/cuda/shared_expert.cu'
            blob = subprocess.check_output(['git', '-C', SOURCE, 'rev-parse', f'{sha}:{path}']).strip()
            if blob != b'f417b49fd69fcb5fe426934d474cbf256f9bd745':
                raise ValueError('Review changed upstream LoRA implementation')
        else:
            raise ValueError(f'Review common patch: {name}')
    return dict(cfg, base=sha, patches=patches)


def main():
    cfg = json.loads((ROOT / 'campaign.json').read_bytes())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sha')
    parser.add_argument('action', choices=['prepare', 'next', 'ada', 'ampere', 'parity', 'control',
                                          *[j['id'] for j in cfg['jobs'] if j.get('recipe')]])
    parser.add_argument('--archive-only', action='store_true', help='Finish an existing isolated build')
    args = parser.parse_args()
    if not re.fullmatch('[a-f0-9]{40}', args.sha) or args.sha == cfg['base']:
        parser.error('Supply a distinct, reviewed full SHA')
    impact = json.loads((STATE / cfg['base'] / args.sha / 'impact.json').read_bytes())
    target = target_config(cfg, impact, args.sha)
    out = RAW / 'integration' / cfg['base'] / args.sha
    out.mkdir(parents=True, exist_ok=True)
    with lease(out / 'integration.lock'):
        automatic = args.action == 'next'
        if automatic:
            current = json.loads((STATE / 'latest.json').read_bytes())
            health = json.loads((STATE / 'health.json').read_bytes())
            if (health['status'] != 'OK' or health['digest'] != current['digest'] or
                    current['config_sha256'] != hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest() or
                    current['impact'] != impact or current['pending'] or
                    current['base'] != cfg['base'] or current['head'] != args.sha or
                    time.time() - (STATE / 'health.json').stat().st_mtime > 7 * 3600):
                parser.error('Refresh radar and review new upstream before continuing')
            args.action = next_action(out, cfg, target, current['queue'])
            print('Stage:', args.action, flush=True)
            if args.action.startswith(('BLOCKED_', 'REVIEW_')):
                return int(args.action != 'REVIEW_RESULTS')
            if (out / f'{args.action}.started.json').exists():
                parser.error('Unfinished stage: review evidence before manual retry')
        def claim():
            if automatic:
                store(out / f'{args.action}.started.json', {'time': time.time(), 'sha': args.sha})
        if args.action == 'prepare':
            print(tree(target, create=True))
            return
        try:
            if args.action in ('ada', 'ampere'):
                with lease(RAW / 'gpu.lock'):
                    claim()
                    result = archive(cfg, target, out, args.action == 'ampere', not args.archive_only)
            else:
                with lease(RAW / 'gpu.lock'):
                    preflight(0)
                    if time.localtime().tm_hour >= 23:
                        raise RuntimeError('Insufficient same-day window')
                    claim()
                    result = gpu_step(cfg, target, out, args.action)
            (out / f'{args.action}.started.json').unlink(missing_ok=True)
            print(json.dumps(result, indent=2))
            return int(result.get('passed') is False or result.get('status') in ('QUALITY_FAILED', 'INVALID_INPUT'))
        except Exception as exc:
            store(out / f'blocked-{time.time_ns()}.json', {'action': args.action, 'error': str(exc)})
            raise


if __name__ == '__main__':
    sys.exit(main())
