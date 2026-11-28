import json
import pathlib
import re
import subprocess
import sys
import time
import urllib.request

root = pathlib.Path(r'D:\AI\evidence\benchmark-models\FLASHNEXT31\ud-iq3-xxs-context')
control = pathlib.Path(r'D:\AI\runtimes\strata-flashnext31\control-prep')
out = root / time.strftime('unsloth-tuning-%Y%m%d-%H%M%S')
out.mkdir()
base = json.loads((root / 'config.json').read_text(encoding='utf-8-sig'))
request = dict(messages=[dict(role='user', content='Implement a complete Python 3 sqlite3 durable job queue module. Include schema setup, enqueue, atomic lease claim, retry backoff, lease expiry, completion and a CLI. Write the module in code only, with full implementations and docstrings.')], temperature=0, stream=True, stream_options={'include_usage':True}, max_tokens=512, chat_template_kwargs={'enable_thinking':False})
(out / 'request.json').write_text(json.dumps(request, indent=2))

def get(path, payload=None, timeout=5):
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request('http://127.0.0.1:18185' + path, data=body,
                                 headers={'Content-Type': 'application/json'})
    return urllib.request.urlopen(req, timeout=timeout)

arms = [
    ('arena-conf065',None,'direct',[]),
    ('arena-conf065-spec4',None,'direct',[]),
    ('arena-mtp4',None,'direct',[]),
    ('budget32-conf065','32','direct',[]),
    ('budget32-prefill16k','32','direct',['--prefill','auto:16384']),
    ('budget32-prefill32k','32','direct',['--prefill','auto:32768']),
    ('budget32-adapt-async','32','direct',['--adapt-async','1']),
    ('budget32-cache-per-layer','32','direct',['--expert-cache-per-layer']),
    ('budget32-workers4','32','direct',['--pool-workers','4']),
    ('budget32-workers6','32','direct',['--pool-workers','6']),
    ('budget32-mtp4-q4','32','direct',[]),
    ('budget32-mtp4-minp035','32','direct',[]),
]

if len(sys.argv) > 1:
    import csv
    pid = sys.argv[1]
    print('Waiting for drafter sweep PID', pid, flush=True)
    while any(len(row) > 1 and row[1] == pid for row in csv.reader(
            subprocess.check_output(['tasklist','/FI',f'PID eq {pid}','/FO','CSV','/NH'],
                                    text=True, errors='replace').splitlines())):
        time.sleep(30)
    time.sleep(10)

for tag, budget, ple, placement in arms:
    context, resident = 262144, 20480
    free = int(subprocess.check_output(['nvidia-smi', '--query-gpu=memory.free', '--format=csv,noheader,nounits'], text=True).splitlines()[0])
    if free < 14500:
        raise RuntimeError(f'GPU is not isolated: only {free} MiB free')

    arm = out / tag
    arm.mkdir()
    cfg = dict(base, log=str(arm / 'engine.log'))
    cfg['args'] = list(cfg['args'])
    cfg['args'][cfg['args'].index('--kv-resident') + 1] = str(resident)
    cfg['args'][cfg['args'].index('--ple-io') + 1] = ple
    index = cfg['args'].index('--resident-budget-gib')
    if budget is None:
        del cfg['args'][index:index + 2]
    else:
        cfg['args'][index + 1] = budget
    cfg['args'] += placement
    cfg['env'] = dict(cfg.get('env', {}), STRATA_ROUTE_TAIL_SKIP='7')
    cfg['drafting'] = 'dflash2'

    cfg['user_args'] = list(cfg.get('user_args', []))
    cfg['user_args'][cfg['user_args'].index('--draft-conf') + 1] = '0.65'
    if tag == 'arena-conf065-spec4':
        cfg['user_args'] += ['--spec','4']
    if 'mtp4' in tag:
        cfg['drafting'] = 'mtp'
        cfg['args'] += ['--mtp',r'D:\AI\models\strata-mtp\rt','--spec','4',
                        '--spec-min-p','0.35' if 'minp035' in tag else '0.5']
        if tag.endswith('-q4'):
            cfg['args'] += ['--mtp-q4','all']
    if '--prefill' in placement:
        index = cfg['args'].index('--prefill')
        cfg['args'][index + 1] = placement[1]
        del cfg['args'][-2:]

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
            if engine.get('context') != context:
                raise RuntimeError(f'Unexpected engine profile: {engine}')
            (arm / 'engine.json').write_text(json.dumps(engine, indent=2))
            source = sorted(root.glob('run-*/06-250000.request.json'))[-1].parent
            cases = [('64k-code', '01-64000', False)]
            for repeat, (case, stem, retrieval) in enumerate(cases):
                request = json.loads((source / (stem + '.request.json')).read_text())
                request['model'] = cfg['model_name']
                if not retrieval:
                    prompt = request['messages'][0]['content'].rsplit('Return the five exact reference numbers', 1)[0]
                    request['messages'][0]['content'] = prompt + 'Implement a complete Python 3 sqlite3 durable job queue module. Include schema setup, enqueue, atomic lease claim, retry backoff, lease expiry, completion and a CLI. Write the module in code only, with full implementations and docstrings.'
                if case == '8k-copy':
                    block = '\n'.join(f'item_{i:04d} = {i * 17}' for i in range(180))
                    request['messages'][0]['content'] = prompt + '\nRepeat exactly this block of code, without fences:\n' + block
                (arm / f'{repeat}.request.json').write_text(json.dumps(request))
                print(tag, case, flush=True)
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
                record = dict(case=case, context=context, resident=engine.get('kv_resident'), repeat=repeat, engine=engine, timings=timings,
                              usage=usage, finish=finish, ttft=first, elapsed=time.monotonic()-start)
                (arm / f'{repeat}.json').write_text(json.dumps(record, indent=2))
                print(tag, repeat, timings, flush=True)
        except Exception as error:
            (arm / 'error.txt').write_text(repr(error))
            print(tag, 'ERROR', repr(error), flush=True)
        finally:
            subprocess.run(['taskkill.exe', '/PID', str(process.pid), '/T'], capture_output=True)
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                subprocess.run(['taskkill.exe', '/PID', str(process.pid), '/T', '/F'], check=True)
                process.wait(timeout=15)
            time.sleep(5)
