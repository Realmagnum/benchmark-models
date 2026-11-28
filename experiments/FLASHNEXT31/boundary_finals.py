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
out = root / time.strftime('boundary-finals-%Y%m%d-%H%M%S')
out.mkdir()
control = pathlib.Path(sys.executable).parent.parent
base = 'http://127.0.0.1:18185'

def call(path, payload=None, timeout=5):
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(base + path, data=data, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)

for tag in ('qns-small',):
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
            runner = pathlib.Path(__file__).with_name('context_gate.py')
            subprocess.run([sys.executable, '-u', str(runner), '--control', str(control),
                            '--tokenizer', cfg['tokenizer'], '--model', cfg['model_name'],
                            '--out', str(directory / 'retrieval'), '--depths', '253800', '253800'],
                           check=True)
        finally:
            subprocess.run(['taskkill.exe','/PID',str(server.pid),'/T','/F'], capture_output=True)
            server.wait(timeout=15)
            time.sleep(5)
