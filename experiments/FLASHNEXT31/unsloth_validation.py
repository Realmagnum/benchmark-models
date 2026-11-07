"""Confirm quality failure modes and compare a longer answer at 250K."""
import json
import pathlib
import subprocess
import sys
import time
import urllib.error
import urllib.request

root = pathlib.Path(sys.argv[1])
source = pathlib.Path(sys.argv[2])
import csv
pid = sys.argv[3]
print('Waiting for combined run PID', pid, flush=True)
while any(len(row)>1 and row[1] == pid for row in csv.reader(
        subprocess.check_output(['tasklist','/FI',f'PID eq {pid}','/FO','CSV','/NH'],
                                text=True, errors='replace').splitlines())):
    time.sleep(20)
time.sleep(10)
candidates = []
for pattern in ('unsloth-final-*', 'unsloth-combined-*'):
    runs = sorted(root.glob(pattern))
    if not runs:
        continue
    for result in runs[-1].glob('*/2.json'):
        data = json.loads(result.read_text())
        if data['usage']['prompt_tokens'] == 249925 and data['usage']['completion_tokens'] == 1536:
            candidates.append((result.parent, data))
if not candidates:
    raise RuntimeError('No completed Unsloth finalists')
profile, timing = min(candidates, key=lambda item:item[1]['elapsed'])
print('Selected', str(profile), timing['elapsed'], flush=True)
source = profile.parent
selected_tag = profile.name

out = root / time.strftime('unsloth-validation-%Y%m%d-%H%M%S')
out.mkdir()
control = pathlib.Path(sys.executable).parent.parent
base = 'http://127.0.0.1:18185'

def call(path, payload=None, timeout=5):
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(base + path, data=data, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)

for tag in (selected_tag,):
    free = int(subprocess.check_output(['nvidia-smi', '--query-gpu=memory.free', '--format=csv,noheader,nounits'],
                                      text=True).splitlines()[0])
    if free < 14500:
        raise RuntimeError(f'GPU not isolated: {free} MiB')
    directory = out / tag
    directory.mkdir()
    profile = source / tag
    cfg = json.loads((profile / 'config.json').read_text())
    cfg['log'] = str(directory / 'engine.log')
    config = directory / 'config.json'
    config.write_text(json.dumps(cfg, indent=2))
    print('Starting', tag, flush=True)
    with (directory / 'server.log').open('wb') as log:
        server = subprocess.Popen([sys.executable, '-u', '-m', 'serve.server', '--engine', 'strata',
                                   '--config', str(config), '--port', '18185', '--no-api-key'],
                                  cwd=control, stdout=log, stderr=subprocess.STDOUT)
        try:
            for _ in range(240):
                if server.poll() is not None:
                    raise RuntimeError(f'Server exited: {tag}')
                try:
                    if call('/metrics').get('engine'):
                        break
                except OSError:
                    time.sleep(2)
            else:
                raise TimeoutError(f'No engine readiness: {tag}')
            quality_runner = pathlib.Path(r'D:\!Projects\benchmark-models\scripts\mirai_validation_quality.py')
            quality = subprocess.run([sys.executable, '-u', str(quality_runner),
                                      '--base-url',base,'--output-dir',str(directory/'quality')])
            print('Quality exit', quality.returncode, flush=True)

            import concurrent.futures
            import re

            source_case = json.loads((source / tag / '1.request.json').read_text())
            original = source_case['messages'][0]['content']
            records = directory / 'stability.jsonl'
            def check(label, content, expected):
                request = dict(source_case, stream=False, max_tokens=512,
                               messages=[{'role':'user','content':content}])
                start = time.monotonic()
                response = call('/v1/chat/completions', request, 1800)
                choice = response['choices'][0]
                usage = response['usage']
                answer = choice['message']['content'] or ''
                passed = re.findall(r'\d+', answer) == expected and choice['finish_reason'] == 'stop'
                if label.startswith(('long-', 'parallel-long')):
                    passed = passed and 249500 <= usage['prompt_tokens'] <= 250500 and response.get('timings', {}).get('cache_n') == 0
                row = dict(label=label, passed=passed, answer=answer, expected=expected,
                           wall_s=time.monotonic()-start, usage=usage, timings=response.get('timings'))
                with records.open('a', encoding='utf-8') as handle:
                    handle.write(json.dumps(row) + '\n')
                print(json.dumps(row), flush=True)
                return passed

            start = time.monotonic()
            keys = re.findall(r'Reference K\d is (\d+)\.', original)
            assert len(keys) == 5
            short = 'Return only the integer 42.'
            with concurrent.futures.ThreadPoolExecutor(2) as pool:
                first = pool.submit(check, 'parallel-long', original, keys)
                for _ in range(100):
                    if call('/metrics').get('live', {}).get('state') == 'reading':
                        break
                    time.sleep(0.2)
                second = pool.submit(check, 'parallel-short', short, ['42'])
                time.sleep(2)
                snapshot = call('/metrics').get('live', {})
                (directory / 'concurrency.json').write_text(json.dumps(snapshot, indent=2))
                if not all(job.result() for job in (first,second)):
                    raise RuntimeError('Concurrent admission smoke failed')
            attempt = 0
            while time.monotonic() - start < 3600:
                attempt += 1
                expected = [str(int(value) + 50000 + 211 * attempt) for value in keys]
                content = re.sub(r'Reference K(\d) is \d+\.',
                                 lambda match: f'Reference K{match[1]} is {expected[int(match[1])]}.', original)
                content = f'Run {attempt}.\n' + content
                if not check(f'long-{attempt}', content, expected):
                    raise RuntimeError('Long retrieval failed')
                if not check(f'short-{attempt}', short, ['42']):
                    raise RuntimeError('Short smoke failed')
            print('Stability hour passed', flush=True)

        finally:
            subprocess.run(['taskkill.exe','/PID',str(server.pid),'/T','/F'], capture_output=True)
            server.wait(timeout=15)
            time.sleep(5)
