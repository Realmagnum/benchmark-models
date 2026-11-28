import json
import pathlib
import re
import subprocess
import sys
import time
import urllib.request

root = pathlib.Path(r'D:\AI\evidence\benchmark-models\FLASHNEXT31\ud-iq3-xxs-context')
control = pathlib.Path(r'D:\AI\runtimes\strata-flashnext31\control-prep')
out = root / time.strftime('unsloth-final-%Y%m%d-%H%M%S')
out.mkdir()
base = json.loads((root / 'config.json').read_text(encoding='utf-8-sig'))
request = dict(messages=[dict(role='user', content='Implement a complete Python 3 sqlite3 durable job queue module. Include schema setup, enqueue, atomic lease claim, retry backoff, lease expiry, completion and a CLI. Write the module in code only, with full implementations and docstrings.')], temperature=0, stream=True, stream_options={'include_usage':True}, max_tokens=512, chat_template_kwargs={'enable_thinking':False})
(out / 'request.json').write_text(json.dumps(request, indent=2))

def get(path, payload=None, timeout=5):
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request('http://127.0.0.1:18185' + path, data=body,
                                 headers={'Content-Type': 'application/json'})
    return urllib.request.urlopen(req, timeout=timeout)

if len(sys.argv) > 1:
    import csv
    pid = sys.argv[1]
    print('Waiting for drafter sweep PID', pid, flush=True)
    while any(len(row) > 1 and row[1] == pid for row in csv.reader(
            subprocess.check_output(['tasklist','/FI',f'PID eq {pid}','/FO','CSV','/NH'],
                                    text=True, errors='replace').splitlines())):
        time.sleep(30)
    time.sleep(10)

screens = []
for pattern in ('unsloth-draft-*','unsloth-ram-*','unsloth-tuning-*'):
    runs = sorted(root.glob(pattern))
    if not runs:
        continue
    for path in runs[-1].glob('*/0.json'):
        row = json.loads(path.read_text())
        if row['case'] == '64k-code' and row['usage']['prompt_tokens'] == 63913 and row['timings'].get('cache_n') == 0:
            screens.append((path.parent, row))
def speed(pair):
    return pair[1]['timings']['predicted_per_second']
classes = [
    ('arena-df2', lambda path, row: path.name.startswith('arena-') and row['engine'].get('drafting') == 'dflash2'),
    ('arena-mtp', lambda path, row: path.name.startswith('arena-') and row['engine'].get('drafting') == 'mtp'),
    ('budget-df2', lambda path, row: path.name.startswith('budget32') and row['engine'].get('drafting') == 'dflash2'),
    ('budget-mtp', lambda path, row: row['engine'].get('drafting') == 'mtp' and
     (path.name.startswith('budget32') or path.name == 'mtp4')),
]
selected = []
for group, eligible in classes:
    candidates = [pair for pair in screens if eligible(*pair)]
    if candidates:
        path, row = max(candidates, key=speed)
        selected.append((group + '-' + path.name, path / 'config.json'))
print('Selected', [(name, str(path)) for name,path in selected], flush=True)

for tag, profile in selected:
    context, resident = 262144, 20480
    free = int(subprocess.check_output(['nvidia-smi', '--query-gpu=memory.free', '--format=csv,noheader,nounits'], text=True).splitlines()[0])
    if free < 14500:
        raise RuntimeError(f'GPU is not isolated: only {free} MiB free')

    arm = out / tag
    arm.mkdir()
    cfg = json.loads(profile.read_text())
    cfg['log'] = str(arm / 'engine.log')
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
            cases = [('128k-code', '02-128000', False),
                     ('250k-retrieval', '06-250000', True),
                     ('250k-code', '07-250000', False),
                     ('250k-linked', '08-250000', True)]

            for repeat, (case, stem, retrieval) in enumerate(cases):
                request = json.loads((source / (stem + '.request.json')).read_text())
                request['model'] = cfg['model_name']
                if not retrieval:
                    prompt = request['messages'][0]['content'].rsplit('Return the five exact reference numbers', 1)[0]
                    request['messages'][0]['content'] = prompt + 'Implement a complete Python 3 sqlite3 durable job queue module. Include schema setup, enqueue, atomic lease claim, retry backoff, lease expiry, completion and a CLI. Write the module in code only, with full implementations and docstrings.'
                if not retrieval:
                    request['max_tokens'] = 1536
                if case == '250k-linked':
                    content = request['messages'][0]['content']
                    content = re.sub(r'Reference K(\d) is (\d+)\.',
                                     lambda m: f'Reference K{m[1]} is {m[2]}. Next after K{m[1]} is K{(int(m[1])+2)%5}.',
                                     content)
                    content = content.rsplit('Return the five exact reference numbers',1)[0]
                    request['messages'][0]['content'] = content + 'Start at K0. Follow Next links and return the five numbers in visit order, including K0, as a JSON array of integers. Output only the array.'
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
