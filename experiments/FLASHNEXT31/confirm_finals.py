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
out = root / time.strftime('confirm-finals-%Y%m%d-%H%M%S')
out.mkdir()
control = pathlib.Path(sys.executable).parent.parent
base = 'http://127.0.0.1:18185'

def call(path, payload=None, timeout=5):
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(base + path, data=data, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)

for tag in ('qns-small', 'ista-tail7'):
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
            quality = sorted(root.glob('quality-finals-*'))[-1] / tag / 'smoke'
            for label, stem, extra in [
                ('arithmetic-thinking', 'arithmetic_integer', {'chat_template_kwargs':{'enable_thinking':True}, 'max_tokens':2048}),
                ('tool-auto', 'tool_five_choice', {'tool_choice':'auto'}),
            ]:
                original = json.loads((quality / (stem + '.request.json')).read_text(encoding='utf-8-sig'))['body']
                original.update(extra)
                try:
                    answer = call('/v1/chat/completions', original, 180)
                except urllib.error.HTTPError as exc:
                    answer = {'status':exc.code, 'error':exc.read().decode(errors='replace')}
                (directory / (label + '.json')).write_text(json.dumps(answer, ensure_ascii=False), encoding='utf-8')
                msg = (answer.get('choices') or [{}])[0].get('message', {})
                print(tag, label, {k:v for k,v in msg.items() if k in ('content','tool_calls')}, flush=True)
            workload = json.loads((profile / '2.request.json').read_text())
            workload.update(max_tokens=4096, stream=False)
            start = time.monotonic()
            answer = call('/v1/chat/completions', workload, 1800)
            elapsed = time.monotonic() - start
            (directory / '250k-extended.json').write_text(json.dumps(dict(response=answer, elapsed=elapsed)), encoding='utf-8')
            print(tag, '250k-extended', answer.get('usage'), answer.get('timings'), elapsed, flush=True)
        finally:
            subprocess.run(['taskkill.exe','/PID',str(server.pid),'/T','/F'], capture_output=True)
            server.wait(timeout=15)
            time.sleep(5)
