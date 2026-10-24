# -*- coding: utf-8 -*-
"""
C16 Benchmark: Qwen3.6-35B-A3B MTP IQ4_XS + Q8nextn vs Baseline vs DFlash.
Covers:
1. Native MTP n2..n5 vs Baseline vs DFlash n4 on standard prompts (@64k).
2. Real-context ladder (64k, 128k, 196k, 245k) on labirint.txt.
3. LiveCodeBench Lite (50 tasks) on the best speculative mode.
"""
import json, os, subprocess, sys, time, urllib.request

ROOT = r"D:\!Projects\benchmark-models"
SERVER = r"D:\AI\runtimes\runtime-mainline\build-cu12\bin\Release\llama-server.exe"
MODEL = r"D:\AI\models\hf\localweights\Qwen3.6-35B-A3B-MTP-IQ4_XS-Q8nextn-GGUF\Qwen3.6-35B-A3B-MTP-IQ4_XS-Q8nextn.gguf"
DFLASH = r"D:\AI\models\hf\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf"
LABIRINT_PATH = os.path.join(ROOT, "corpus", "labirint.txt")
PORT = 8110

PROMPTS = [
    "Write a Python function to compute the nth Fibonacci number and explain it.\n",
    "Explain in detail how TCP three-way handshake works.\n",
    "Write a regex to validate IPv4 addresses in Python.\n",
    "Describe the main data structures in Python and their use cases.\n",
]

def kill():
    subprocess.run(['taskkill', '/F', '/IM', 'llama-server.exe'], capture_output=True)
    out = subprocess.check_output(['netstat', '-ano'], text=True, errors='ignore')
    pids = set()
    for line in out.splitlines():
        if f':{PORT} ' in line and 'LISTENING' in line:
            pids.add(line.split()[-1])
    for pid in pids:
        subprocess.run(['taskkill', '/F', '/PID', pid], capture_output=True)
    time.sleep(2)

def health(timeout=240):
    t = time.time()
    while time.time() - t < timeout:
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{PORT}/health', timeout=3) as r:
                if json.load(r).get('status') == 'ok':
                    return True
        except Exception:
            pass
        time.sleep(3)
    return False

def completion(prompt, n_predict=200):
    body = json.dumps({
        'prompt': prompt,
        'n_predict': n_predict,
        'temperature': 0,
        'seed': 7,
        'cache_prompt': False
    }).encode()
    req = urllib.request.Request(f'http://127.0.0.1:{PORT}/completion', body, {'Content-Type': 'application/json'})
    t = time.time()
    with urllib.request.urlopen(req, timeout=300) as r:
        o = json.load(r)
    tm = o.get('timings', {})
    return {
        'pps': tm.get('predicted_per_second'),
        'n': tm.get('predicted_n'),
        'wall': time.time() - t,
        'content': o.get('content', '')
    }

def get_vram():
    try:
        return subprocess.check_output(['nvidia-smi', '--query-gpu=memory.used', '--format=csv,noheader'], text=True).strip()
    except Exception:
        return 'N/A'

def run_speed_matrix():
    print("=== [1/3] Speed Matrix @ 64k ===", flush=True)
    env = dict(os.environ)
    env['PATH'] = r'C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;' + env.get('PATH', '')

    configs = [
        ('baseline', None, None, None),
        ('mtp_n2', None, 'draft-mtp', 2),
        ('mtp_n3', None, 'draft-mtp', 3),
        ('mtp_n4', None, 'draft-mtp', 4),
        ('mtp_n5', None, 'draft-mtp', 5),
        ('dflash_n4', DFLASH, 'draft-dflash', 4),
    ]

    results = []
    for name, draft_path, stype, nmax in configs:
        kill()
        args = [
            SERVER, '-m', MODEL, '--alias', 'local', '-ngl', '999',
            '-c', '65536', '-ctk', 'q4_0', '-ctv', 'q4_0', '-fa', 'on',
            '-t', '12', '-b', '2048', '-ub', '512', '-np', '1',
            '--host', '127.0.0.1', '--port', str(PORT)
        ]
        if stype == 'draft-mtp':
            # For native MTP inside base model, draft is base model itself or omitted
            args += ['--spec-type', 'draft-mtp', '--spec-draft-n-min', '1', '--spec-draft-n-max', str(nmax)]
        elif stype == 'draft-dflash':
            args += [
                '--model-draft', draft_path, '--spec-type', 'draft-dflash',
                '--spec-draft-n-min', '1', '--spec-draft-n-max', str(nmax),
                '--spec-draft-ngl', '999'
            ]

        log_file = os.path.join(ROOT, 'scripts', f'c16_{name}_64k.log')
        lf = open(log_file, 'w', encoding='utf-8')
        p = subprocess.Popen(args, stdout=lf, stderr=subprocess.STDOUT, env=env)

        if not health():
            print(f"[{name}] Failed to start server", flush=True)
            results.append({'config': name, 'error': 'start_failed'})
            p.kill()
            lf.close()
            continue

        vram = get_vram()
        print(f"[{name}] Server ready, VRAM: {vram}", flush=True)
        vals = []
        for i, prompt in enumerate(PROMPTS):
            try:
                res = completion(prompt)
                vals.append(res)
                print(f"  run {i+1}: {res['pps']:.2f} t/s ({res['n']} tokens in {res['wall']:.2f}s)", flush=True)
            except Exception as e:
                print(f"  run {i+1} ERROR: {e}", flush=True)
            time.sleep(1)

        pps_mean = round(sum(x['pps'] for x in vals) / len(vals), 2) if vals else None
        res_row = {'config': name, 'vram': vram, 'pps_mean': pps_mean, 'runs': vals}
        results.append(res_row)
        print(f"[{name}] Mean TG: {pps_mean} t/s\n", flush=True)

        try:
            p.terminate()
            time.sleep(2)
            p.kill()
        except Exception:
            pass
        lf.close()

    return results

if __name__ == '__main__':
    res = run_speed_matrix()
    with open(os.path.join(ROOT, 'scripts', 'c16_speed_matrix.json'), 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print("=== Speed matrix complete ===", flush=True)
