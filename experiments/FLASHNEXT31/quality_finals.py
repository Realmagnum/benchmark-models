"""Run the shared quality battery on the 250K finalists, sequentially."""
import json
import pathlib
import subprocess
import sys
import time
import urllib.request

repo = pathlib.Path(r'D:\!Projects\benchmark-models')
evidence = pathlib.Path(r'D:\AI\evidence\benchmark-models\FLASHNEXT31\ud-iq3-xxs-context')
control = pathlib.Path(sys.executable).parent.parent
source = pathlib.Path(sys.argv[1])
out = evidence / time.strftime('quality-finals-%Y%m%d-%H%M%S')
out.mkdir()
port = 18185
base_url = f'http://127.0.0.1:{port}'

def metrics():
    with urllib.request.urlopen(base_url + '/metrics', timeout=2) as response:
        return json.load(response)

# Keep the existing speed experiment isolated while it finishes.
while len(list(source.glob('*/2.json'))) < 4:
    if not any('16452' == line.strip().split(',')[1].strip('"')
               for line in subprocess.check_output(['tasklist', '/FI', 'PID eq 16452', '/FO', 'CSV', '/NH'],
                                                   text=True, errors='replace').splitlines() if ',' in line):
        raise RuntimeError('Speed experiment ended before all four results were saved')
    time.sleep(15)

scores = [(path.parent, json.loads(path.read_text())) for path in source.glob('*/2.json')]
scores = [(arm, row) for arm, row in scores if row['usage']['prompt_tokens'] >= 249500
          and row['timings'].get('cache_n') == 0 and row['usage']['completion_tokens'] >= 500]
if len(scores) != 4:
    raise RuntimeError('Incomplete matched speed matrix')
by_decode = sorted(scores, key=lambda pair: pair[1]['timings']['predicted_per_second'], reverse=True)
by_elapsed = sorted(scores, key=lambda pair: pair[1]['elapsed'])
selected = list(dict.fromkeys([by_decode[0][0], by_elapsed[0][0], by_decode[1][0]]))
print('Selected', [arm.name for arm in selected], flush=True)
time.sleep(20)

for arm in selected:
    free = int(subprocess.check_output(['nvidia-smi', '--query-gpu=memory.free', '--format=csv,noheader,nounits'],
                                      text=True).splitlines()[0])
    if free < 14500:
        raise RuntimeError(f'GPU is not isolated: {free} MiB free')
    directory = out / arm.name
    directory.mkdir()
    cfg = json.loads((arm / 'config.json').read_text())
    cfg['log'] = str(directory / 'engine.log')
    config = directory / 'config.json'
    config.write_text(json.dumps(cfg, indent=2))
    print('Starting', arm.name, flush=True)
    with (directory / 'server.log').open('wb') as log:
        server = subprocess.Popen([sys.executable, '-u', '-m', 'serve.server', '--engine', 'strata',
                                   '--config', str(config), '--port', str(port), '--no-api-key'],
                                  cwd=control, stdout=log, stderr=subprocess.STDOUT)
        try:
            for _ in range(240):
                if server.poll() is not None:
                    raise RuntimeError(f'Server exited: {arm.name}')
                try:
                    if metrics().get('engine'):
                        break
                except OSError:
                    time.sleep(2)
            else:
                raise TimeoutError(f'No engine readiness: {arm.name}')
            smoke = subprocess.run([sys.executable, str(repo / 'scripts' / 'mirai_validation_quality.py'),
                                    '--base-url', base_url, '--output-dir', str(directory / 'smoke')])
            print('Quality exit', arm.name, smoke.returncode, flush=True)
        finally:
            subprocess.run(['taskkill.exe', '/PID', str(server.pid), '/T', '/F'], capture_output=True)
            server.wait(timeout=15)
            time.sleep(5)
