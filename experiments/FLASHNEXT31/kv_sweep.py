import json
import pathlib
import re
import subprocess
import sys
import time
import urllib.request

root = pathlib.Path(r'D:\AI\evidence\benchmark-models\FLASHNEXT31\ud-iq3-xxs-context')
control = pathlib.Path(r'D:\AI\runtimes\strata-flashnext31\control-prep')
out = root / time.strftime('kv-sweep-%Y%m%d-%H%M%S')
out.mkdir()
base = json.loads((root / 'config.json').read_text(encoding='utf-8-sig'))
source = sorted(root.glob('run-*/01-64000.request.json'))[-1]
request = json.loads(source.read_text())
request['messages'][0]['content'] += '\nIgnore the extraction request above. Write a complete Python module for a persistent job queue using sqlite3. Include recovery, retry backoff, transactional job claims, lease renewal and a CLI. Output code only, without explanations.'
request['max_tokens'] = 512
(out / 'request.json').write_text(json.dumps(request, indent=2))

def get(path, payload=None, timeout=5):
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request('http://127.0.0.1:18185' + path, data=body,
                                 headers={'Content-Type': 'application/json'})
    return urllib.request.urlopen(req, timeout=timeout)

arms = [(262144, 32768), (262144, 24576), (262144, 20480), (196608, 32768),
        (131072, 32768), (65536, 32768)]
for context, resident in arms:
    free = int(subprocess.check_output(['nvidia-smi', '--query-gpu=memory.free', '--format=csv,noheader,nounits'], text=True).splitlines()[0])
    if free < 14500:
        raise RuntimeError(f'GPU is not isolated: only {free} MiB free')
    tag = f'{context}-{resident}'
    arm = out / tag
    arm.mkdir()
    cfg = dict(base, log=str(arm / 'engine.log'))
    cfg['args'] = list(cfg['args'])
    for flag, value in [('--max-context', context), ('--kv-resident', resident)]:
        cfg['args'][cfg['args'].index(flag) + 1] = str(value)
    config_file = arm / 'config.json'
    config_file.write_text(json.dumps(cfg, indent=2))
    print('Starting', tag, flush=True)
    with (arm / 'server.log').open('wb') as log:
        process = subprocess.Popen([sys.executable, '-u', '-m', 'serve.server', '--engine', 'strata',
                                    '--config', str(config_file), '--port', '18185', '--no-api-key'],
                                   cwd=control, stdout=log, stderr=subprocess.STDOUT)
        try:
            for _ in range(240):
                if process.poll() is not None:
                    raise RuntimeError(f'Engine exited {process.returncode}')
                try:
                    with get('/metrics') as response:
                        ready = json.load(response)
                    if ready.get('engine'):
                        break
                except OSError:
                    time.sleep(2)
            else:
                raise TimeoutError('Server not ready')
            engine = ready['engine']
            if engine.get('context') != context or engine.get('kv_resident') != resident or engine.get('drafting') != 'dflash2':
                raise RuntimeError(f'Unexpected engine profile: {engine}')
            (arm / 'engine.json').write_text(json.dumps(engine, indent=2))
            for repeat in range(2):
                start = time.monotonic()
                finish = timings = usage = first = None
                done = False
                with get('/v1/chat/completions', request, 1800) as response, (arm / f'{repeat}.sse').open('wb') as raw:
                    for line in response:
                        raw.write(line)
                        if not line.startswith(b'data: '):
                            continue
                        if line[6:].strip() == b'[DONE]':
                            done = True
                            break
                        event = json.loads(line[6:])
                        timings = event.get('timings') or timings
                        usage = event.get('usage') or usage
                        for choice in event.get('choices', []):
                            finish = choice.get('finish_reason') or finish
                            if first is None and choice.get('delta', {}).get('content'):
                                first = time.monotonic() - start
                if not done or not finish or not timings or not usage:
                    raise RuntimeError('Incomplete SSE')
                record = dict(context=context, resident=resident, repeat=repeat, engine=engine, timings=timings,
                              usage=usage, finish=finish, ttft=first, elapsed=time.monotonic()-start)
                (arm / f'{repeat}.json').write_text(json.dumps(record, indent=2))
                print(tag, repeat, timings, flush=True)
        finally:
            subprocess.run(['taskkill.exe', '/PID', str(process.pid), '/T'], capture_output=True)
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                subprocess.run(['taskkill.exe', '/PID', str(process.pid), '/T', '/F'], check=True)
                process.wait(timeout=15)
            time.sleep(5)
