"""Authorized Swift intake and sequential gateway benchmark; abort on external state drift."""
import argparse
import datetime
import hashlib
import json
import pathlib
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import threading

HERE = pathlib.Path(__file__).resolve().parent
GATEWAY = pathlib.Path('D:/!Projects/llama-swap')
AI = pathlib.Path('D:/AI')
PYTHON = pathlib.Path('C:/Users/realmagnum/AppData/Local/Programs/Python/Python312/python.exe')
URL = 'http://127.0.0.1:9292'
SWIFT = 'swift1.5-flash-next-strata*nospec-1slot-iq2-xs*{}k'
BASE = 'qwen3.8-flash-next-strata*nospec-1slot-iq2-xs*64k'

def api(path, body=None, method=None):
    req = urllib.request.Request(URL + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={'Content-Type': 'application/json'}, method=method)
    with urllib.request.urlopen(req, timeout=1800) as response:
        return json.load(response)

def sha(path):
    with pathlib.Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def run(command, evidence, label):
    print('STEP', label, flush=True)
    with (evidence / (label + '.log')).open('w', encoding='utf-8') as f:
        p = subprocess.run([str(x) for x in command], stdout=f, stderr=subprocess.STDOUT)
    if p.returncode:
        raise RuntimeError(f'{label} failed, exit {p.returncode}; see evidence log')

def powershell(code, evidence, label):
    run(['powershell.exe', '-NoLogo', '-NoProfile', '-NonInteractive', '-Command', code], evidence, label)

def entry(model, cfg, context, validation):
    return f'''  "{model}":
    name: "{model}"
    description: "Flash-Next GSQ-RCO IQ2_XS, Strata, INT8 KV, one slot, no speculation. {validation}"
    cmd: >-
      {PYTHON.as_posix()} -u D:/AI/projects/Strata/serve/server.py
      --engine strata --config {cfg.as_posix()} --host 127.0.0.1 --port ${{PORT}}
    proxy: http://127.0.0.1:${{PORT}}
    useModelName: "{model}"
    concurrencyLimit: 1
    metadata:
      test_profile: true
      validation: configuration-only
    capabilities:
      context: {context}
      tools: true
      in: [text]
      out: [text]
'''

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true', help='Run the user-authorized download and benchmark')
    parser.add_argument('--workers', type=int, default=64)
    parser.add_argument('--output-status', required=True)
    args = parser.parse_args()
    if not args.execute:
        print('Dry run. Stages: download/SHA -> native pack -> state drift gate -> gateway registration -> smoke -> short/context/reasoning A/B -> larger Swift contexts -> restore original state')
        return
    stamp = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).strftime('%Y%m%d-%H%M%S')
    evidence = AI / 'evidence/benchmark-models/SWIFT15' / stamp
    evidence.mkdir(parents=True)
    statefile = evidence / 'pipeline-state.json'
    output = pathlib.Path(args.output_status)
    stage = 'starting'
    mutated = False
    initial = None
    profiles = {}
    outcomes = {}
    error = None
    telemetry_stop = threading.Event()
    telemetry_thread = None
    def save(status):
        data = {'status': status, 'stage': stage, 'evidence': str(evidence), 'outcomes': outcomes, 'error': error}
        statefile.write_text(json.dumps(data, indent=2), encoding='utf-8')
        output.write_text('# Swift 1.5 Flash-Next\n\n' + f'Статус: {status}. Этап: {stage}.\n\n' + f'Evidence: {evidence}\n\n' + ('Ошибка: ' + error + '\n\n' if error else '') + '```json\n' + json.dumps(outcomes, ensure_ascii=False, indent=2) + '\n```\n', encoding='utf-8')
        print('STATE', status, stage, flush=True)
    try:
        initial = {'profiles': api('/api/profiles'), 'running': api('/running')}
        (evidence / 'initial-gateway.json').write_text(json.dumps(initial, indent=2))
        stage = 'download'
        save('running')
        run([PYTHON, '-u', HERE / 'download.py', '--download', '--ranges', '--workers', args.workers], evidence, 'download')
        from download import FILES, ROOT
        stage = 'sha-and-pack'
        save('running')
        for name, size, expected in FILES:
            path = ROOT / name
            if path.stat().st_size != size or sha(path) != expected:
                raise RuntimeError('Artifact verification failed: ' + name)
        outcomes['download'] = 'two shards SHA-256 verified'
        expected_engine = json.loads((HERE / 'manifest.yaml').read_text())['inputs']['runtime_sha256']
        if sha(AI / 'runtimes/strata/engine/strata.exe') != expected_engine:
            raise RuntimeError('Strata engine changed since preparation; refresh protocol before benchmark')
        pack = AI / 'models/strata-packs/swift15-iq2_xs'
        run([PYTHON, AI / 'projects/Strata/tools/iq_pack.py', '--gguf', ROOT / FILES[0][0], '--out', pack], evidence, 'pack')
        outcomes['pack'] = 'native pack/tokenizer created without base weights or duplicated experts.bin'
        base_pack = AI / 'models/strata-packs/swift15-baseline-iq2_xs'
        base_model = AI / 'models/strata/IQ2_XS/Qwen3.8-Flash-Next-GSQ-RCO-IQ2_XS-00001-of-00002.gguf'
        run([PYTHON, AI / 'projects/Strata/tools/iq_pack.py', '--gguf', base_model, '--out', base_pack], evidence, 'baseline-pack')
        (evidence / 'baseline-sha256.json').write_text(json.dumps({p.name: sha(p) for p in base_model.parent.glob('*.gguf')}, indent=2))
        # Canonical model registry: append only the two verified artifacts, preserving other work.
        catalog = HERE.parents[1] / 'catalog_models.yaml'
        text = catalog.read_text(encoding='utf-8-sig')
        import yaml
        registry = yaml.safe_load(text)
        for name, size, expected in FILES:
            identifier = 'swift15-iq2-xs-' + ('shard1' if '00001' in name else 'shard2')
            if not any(x.get('id') == identifier for x in registry['artifacts']):
                artifact = {'id': identifier, 'kind': 'model', 'path': str((ROOT / name).relative_to(AI)), 'source_path': str(ROOT / name), 'bytes': size, 'sha256': expected, 'integrity': 'sha256-verified', 'status': 'downloaded-verified', 'source': {'repository': 'ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF', 'revision': '99bb8f7f95c7aa7b24a36a7786a4f657b30f5d3d'}, 'consumers': ['llama-swap/SWIFT15'], 'evidence': [str(evidence)]}
                text += yaml.safe_dump([artifact], sort_keys=False)
        catalog.write_text(text, encoding='utf-8')
        stage = 'gateway-state-gate'
        save('running')
        current = {'profiles': api('/api/profiles'), 'running': api('/running')}
        before = {x['model'] for x in initial['running']['running']}
        now = {x['model'] for x in current['running']['running']}
        if current['profiles']['active'] != initial['profiles']['active'] or not now.issubset(before):
            raise RuntimeError('External gateway state changed during download; benchmark deferred to avoid collision')
        cfgpath = GATEWAY / 'config.yaml'
        live = cfgpath.read_text(encoding='utf-8-sig')
        original_hash = sha(cfgpath)
        (evidence / 'gateway-before.yaml').write_text(live, encoding='utf-8')
        # Extract PLE shard from metadata; Swift's shard order is different from base Qwen.
        sys.path.insert(0, str(AI / 'projects/Strata/tools'))
        from gguf_reader import GGUFFile
        ple = next(ROOT / name for name, _, _ in FILES if any(t.name == 'per_layer_token_embd.weight' for t in GGUFFile(ROOT / name).tensors))
        candidate = json.loads((HERE / 'runtime-candidate.json').read_text())
        candidate['args'] += ['--ple-gguf', str(ple)]
        records = ''
        for k, context in [(64, 65536), (128, 131072), (256, 262144)]:
            cfg = json.loads(json.dumps(candidate))
            cfg['args'][cfg['args'].index('--max-context') + 1] = str(context)
            model = SWIFT.format(k)
            cfg['model_name'] = model
            cfg['log'] = str(GATEWAY / f'logs/swift15-{k}k-engine.log')
            path = HERE / f'runtime-{k}k.json'
            path.write_text(json.dumps(cfg, indent=2))
            profiles[model] = (path, context, pack / 'tokenizer')
            records += entry(model, path, context, 'Prepared; benchmark in progress.')
        baseline = json.loads((GATEWAY / 'profiles/strata-iq2_xs.json').read_text())
        baseline['args'] = ['--pack', str(base_pack), '--native', str(base_model), '--ple-gguf', str(base_model.parent / 'Qwen3.8-Flash-Next-GSQ-RCO-IQ2_XS-00002-of-00002.gguf'), '--expert-cache', 'auto', '--prefill', 'auto', '--spec', '0', '--max-context', '65536', '--kv', 'int8', '--kv-resident', '32768']
        baseline['tokenizer'] = str(base_pack / 'tokenizer')
        baseline['model_name'] = BASE
        baseline['log'] = str(GATEWAY / 'logs/swift15-baseline-engine.log')
        baseline.pop('draft_vocab', None)
        baseline.pop('port', None)
        path = HERE / 'runtime-baseline-64k.json'
        path.write_text(json.dumps(baseline, indent=2))
        profiles[BASE] = (path, 65536, pathlib.Path(baseline['tokenizer']))
        records += entry(BASE, path, 65536, 'Matched no-spec baseline for Swift experiment.')
        if any(model in live for model in profiles):
            raise RuntimeError('Experiment entries already exist; inspect before reapplying')
        patched = live.replace('models:\n', 'models:\n' + records, 1)
        marker = '          members: ['
        if marker not in patched:
            raise RuntimeError('GPU group marker missing')
        patched = patched.replace(marker, marker + ', '.join(json.dumps(x) for x in profiles) + ', ', 1)
        candidate_path = evidence / 'gateway-candidate.yaml'
        candidate_path.write_text(patched, encoding='utf-8')
        run([GATEWAY / 'bin/llama-swap.exe', '-config', candidate_path, '-validate'], evidence, 'validate')
        if sha(cfgpath) != original_hash:
            raise RuntimeError('Live config changed concurrently')
        # Only after all independent preparation and validation: authorized temporary switch.
        if api('/api/profiles')['active'] != initial['profiles']['active']:
            raise RuntimeError('Profile drift before reload')
        current_running = {x['model'] for x in api('/running')['running']}
        if not current_running.issubset(before):
            raise RuntimeError('Runtime drift before reload')
        powershell("$p=Get-CimInstance Win32_Process -Filter \"Name = 'llama-swap.exe'\" | Where-Object {$_.ExecutablePath -eq 'D:\\!Projects\\llama-swap\\bin\\llama-swap.exe'}; if(-not $p -or $p.CommandLine -match 'watch-config'){throw 'Gateway owner/watch mode not approved'}; if(-not (Get-ScheduledTask -TaskName LlamaSwapLocal -ErrorAction SilentlyContinue)){throw 'Owned task missing'}", evidence, 'lifecycle-preflight')
        mutated = True
        for model in current_running:
            api('/api/models/unload/' + urllib.parse.quote(model, safe=''), {}, 'POST')
        cfgpath.write_text(patched, encoding='utf-8')
        powershell("& 'D:/!Projects/llama-swap/stop.ps1'; Start-ScheduledTask -TaskName 'LlamaSwapLocal'", evidence, 'reload')
        for _ in range(120):
            try:
                if SWIFT.format(64) in {m['id'] for m in api('/v1/models')['data']}:
                    break
            except Exception:
                pass
            time.sleep(1)
        else:
            raise RuntimeError('New gateway roster not ready')
        api('/api/profiles/active', {'name': initial['profiles']['active']}, 'PUT')
        outcomes['gateway_registration'] = list(profiles)
        def telemetry():
            import psutil
            with (evidence / 'telemetry.jsonl').open('w', encoding='utf-8') as f:
                while not telemetry_stop.is_set():
                    gpu = subprocess.run(['nvidia-smi', '--query-gpu=timestamp,memory.used,utilization.gpu,power.draw,clocks.sm,clocks.mem', '--format=csv,noheader,nounits'], capture_output=True, text=True)
                    f.write(json.dumps({'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'gpu': gpu.stdout.strip(), 'ram': psutil.virtual_memory()._asdict(), 'swap': psutil.swap_memory()._asdict()}) + '\n')
                    f.flush()
                    telemetry_stop.wait(5)
        telemetry_thread = threading.Thread(target=telemetry, daemon=True)
        telemetry_thread.start()
        def phase(model, name, extra=()):
            if api('/api/profiles')['active'] != initial['profiles']['active']:
                raise RuntimeError('External active-profile change; stop benchmark')
            if any(x['model'] not in profiles for x in api('/running')['running']):
                raise RuntimeError('Another runtime appeared; stop benchmark to avoid GPU collision')
            folder = evidence / (model.split('*')[0] + '-' + name + '-' + str(len(outcomes)))
            run([PYTHON, HERE / 'run.py', '--model', model, '--tokenizer', profiles[model][2], '--out', folder,
                 '--phase', name, *extra], evidence, folder.name)
            rows = json.loads((folder / 'results.json').read_text(encoding='utf-8'))
            outcomes[folder.name] = [{k: r.get(k) for k in ('case', 'correct', 'completed', 'usage', 'timings', 'wall_s', 'ttft_content_s')} for r in rows]
            save('running')
        stage = 'smoke-and-matched-64k-benchmark'
        save('running')
        for model in [SWIFT.format(64), BASE]:
            phase(model, 'smoke')
        for model in [SWIFT.format(64), BASE, BASE, SWIFT.format(64)]:
            phase(model, 'performance')
        for model in [SWIFT.format(64), BASE]:
            phase(model, 'context', ['--lengths', '8000', '32000', '60000'])
            phase(model, 'reasoning')
        stage = 'swift-context-ladder'
        save('running')
        for k, lengths in [(128, ['120000']), (256, ['200000', '250000'])]:
            model = SWIFT.format(k)
            phase(model, 'smoke')
            phase(model, 'context', ['--lengths', *lengths])
        stage = 'basic-benchmark-complete'
        outcomes['limits'] = 'Initial no-spec benchmark only. Not full LCB/GPQA/Terminal-Bench reproduction. MTP and large quality suites remain planned. Download activity or other background loads must be checked in telemetry before claiming a matched speed win.'
        save('partial')
    except Exception as exc:
        error = f'{type(exc).__name__}: {exc}'
        save('failed')
    finally:
        if mutated and initial:
            try:
                stage_before_restore = stage
                stage = 'restore-initial-gateway-state'
                for row in api('/running')['running']:
                    if row['model'] in profiles:
                        api('/api/models/unload/' + urllib.parse.quote(row['model'], safe=''), {}, 'POST')
                if api('/api/profiles')['active'] == initial['profiles']['active'] and not api('/running')['running']:
                    for row in initial['running']['running']:
                        api('/upstream/' + urllib.parse.quote(row['model'], safe='') + '/v1/models')
                else:
                    outcomes['restore_note'] = 'External profile/runtime state present; preserved instead of overwriting'
                outcomes['restored'] = {'profile': api('/api/profiles')['active'], 'running': [x['model'] for x in api('/running')['running']]}
                stage = stage_before_restore
            except Exception as exc:
                outcomes['restore_error'] = f'{type(exc).__name__}: {exc}'
                error = error or 'Restoration needs attention'
        telemetry_stop.set()
        if telemetry_thread:
            telemetry_thread.join(10)
        save('failed' if error else 'partial')
        manifest = json.loads((HERE / 'manifest.yaml').read_text())
        manifest['experiment']['status'] = 'blocked' if error else 'partial'
        manifest['pipeline_evidence'] = str(evidence)
        manifest['pipeline_error'] = error
        (HERE / 'manifest.yaml').write_text(json.dumps(manifest, indent=2))
        report = HERE.parents[1] / 'docs/RESULTS/2026-10-26_SWIFT15-initial.md'
        report.write_text('# SWIFT15 — initial local evaluation\n\nStatus: ' + ('blocked' if error else 'partial') + '\n\nLast stage: ' + stage + '\n\n' + ('Error: ' + error + '\n\n' if error else '') + 'Protocol: [plan](../../experiments/SWIFT15/plan.md).\n\nRaw evidence: `' + str(evidence) + '`.\n\nThe pipeline state and per-request raw SSE contain the completed gates, usage, runtime timings and correctness. No full LCB/GPQA/Terminal-Bench score or MTP comparison is established by this run.\n', encoding='utf-8')
        index = report.parent / 'README.md'
        text = index.read_text(encoding='utf-8')
        if report.name not in text:
            text += '\n- [SWIFT15 initial local evaluation](' + report.name + ') — status and evidence; full public quality suites remain unverified.\n'
            index.write_text(text, encoding='utf-8')

if __name__ == '__main__':
    main()
