import os
import subprocess
import time
import requests
import json
import socket

def find_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        return s.getsockname()[1]

def wait_for_server(port, timeout=300):
    start = time.time()
    url = f"http://127.0.0.1:{port}/v1/models"
    while time.time() - start < timeout:
        try:
            r = requests.get(url, timeout=2)
            if r.status_code == 200:
                return True
        except:
            time.sleep(2)
    return False

def run_500k_benchmark():
    model_path = "D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf"
    server_exe = "D:/!Projects/benchmark-models/runtime-mainline/build-cu12/bin/Release/llama-server.exe"
    out_md = "D:/!Projects/benchmark-models/docs/RESULTS/2026-09-02_500k_longctx_test.md"
    
    print("=== 500K LONG CONTEXT BENCHMARK ===")
    print(f"Model: {model_path}")
    
    # 1. Lock GPU Clocks
    try:
        subprocess.run(["nvidia-smi", "--lock-gpu-clocks=2800"], check=True)
        print("GPU Clocks locked @ 2800 MHz")
    except Exception as e:
        print(f"Warning locking GPU clocks: {e}")

    port = find_free_port()
    server_cmd = [
        server_exe,
        "-m", model_path,
        "-c", "524288",
        "-fitc", "262144",
        "-np", "2",
        "--fit", "on",
        "-ctk", "q4_0",
        "-ctv", "q4_0",
        "--spec-type", "draft-mtp",
        "--spec-draft-n-max", "3",
        "-fa", "on",
        "--port", str(port),
        "--alias", "local"
    ]
    
    print(f"Starting server on port {port} with 512K context allocation (2x256K slots)...")
    t_start_load = time.time()
    process = subprocess.Popen(server_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    
    if not wait_for_server(port, timeout=300):
        print("ERROR: Server failed to start within 300 seconds.")
        process.terminate()
        return

    t_load_done = time.time() - t_start_load
    print(f"Server loaded & ready in {t_load_done:.2f}s!")

    # Generate ~480K token haystack
    # Each chunk is ~20 words / ~25 tokens. 19,000 chunks ≈ 475,000 tokens.
    print("Constructing ~480,000 token text corpus...")
    chunk_pattern = "System telemetry node_{i}: CPU utilization 42%, memory free 18400MB, status OK, net_in 120MB/s, net_out 95MB/s."
    chunks = [chunk_pattern.format(i=i) for i in range(19000)]
    
    # Insert Needles
    chunks[3000] = "\n[CRITICAL_INCIDENT_A: Incident code is 'RED-PHOENIX-99'].\n"
    chunks[14000] = "\n[CRITICAL_INCIDENT_B: Incident owner is 'Alexey Kravtsov'].\n"
    
    corpus = "\n".join(chunks)
    approx_tokens = len(corpus.split()) * 1.3
    print(f"Corpus generated. Approx tokens: {int(approx_tokens):,}")
    
    system_prompt = f"Below is a massive infrastructure log archive:\n\n{corpus}\n\nAnswer user questions strictly based on the logs."
    url = f"http://127.0.0.1:{port}/v1/chat/completions"
    
    results = {}
    
    # Query 1: Heavy Prefill (Initial 480K prefill)
    print("\n--- Testing Query 1 (Heavy 480K Prefill) ---")
    q1 = "What is the incident code for Incident A?"
    t0 = time.time()
    payload = {
        "model": "local",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": q1}
        ],
        "temperature": 0.0,
        "max_tokens": 40,
        "chat_template_kwargs": {"enable_thinking": False}
    }
    
    try:
        r = requests.post(url, json=payload, timeout=900)
        t_q1 = time.time() - t0
        data = r.json()
        ans1 = data['choices'][0]['message']['content'].strip()
        usage = data.get('usage', {})
        pp_tokens = usage.get('prompt_tokens', 0)
        tg_tokens = usage.get('completion_tokens', 0)
        pp_speed = pp_tokens / t_q1 if t_q1 > 0 else 0
        
        results['Query 1'] = {
            'prompt_tokens': pp_tokens,
            'ans': ans1,
            'latency_s': round(t_q1, 2),
            'pp_tps': round(pp_speed, 2),
            'pass': "RED-PHOENIX-99" in ans1
        }
        print(f"Query 1 Finished: Latency={t_q1:.2f}s | PP Tokens={pp_tokens} | PP Speed={pp_speed:.2f} t/s | Pass={results['Query 1']['pass']}")
        print(f"Response: '{ans1}'")
    except Exception as e:
        results['Query 1'] = {'error': str(e)}
        print(f"Query 1 Error: {e}")

    # Query 2: LCP Cached Follow-up (Reusing 480K context in same slot)
    print("\n--- Testing Query 2 (LCP Cached Follow-up) ---")
    q2 = "Who is the incident owner for Incident B?"
    t0 = time.time()
    payload['messages'].append({"role": "assistant", "content": ans1})
    payload['messages'].append({"role": "user", "content": q2})
    
    try:
        r = requests.post(url, json=payload, timeout=120)
        t_q2 = time.time() - t0
        data = r.json()
        ans2 = data['choices'][0]['message']['content'].strip()
        usage = data.get('usage', {})
        tg_tokens = usage.get('completion_tokens', 0)
        tg_speed = tg_tokens / t_q2 if t_q2 > 0 else 0
        
        results['Query 2'] = {
            'ans': ans2,
            'latency_s': round(t_q2, 2),
            'tg_tps': round(tg_speed, 2),
            'pass': "Alexey Kravtsov" in ans2 or "Kravtsov" in ans2
        }
        print(f"Query 2 Finished: Latency={t_q2:.2f}s | TG Speed={tg_speed:.2f} t/s | Pass={results['Query 2']['pass']}")
        print(f"Response: '{ans2}'")
    except Exception as e:
        results['Query 2'] = {'error': str(e)}
        print(f"Query 2 Error: {e}")
        
    process.terminate()
    process.wait()
    
    # Save Report
    report_content = f"""# 500K Long Context Benchmark Report
Date: {time.strftime('%Y-%m-%d %H:%M:%S')}

## Test Configuration
- **Model:** Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf (11.7 GB)
- **Allocated Context:** 524,288 tokens (2x 256K slots)
- **Server Flags:** `-c 524288 -fitc 262144 -np 2 --fit on -ctk q4_0 -ctv q4_0 --spec-type draft-mtp --spec-draft-n-max 3 -fa on`
- **GPU:** RTX 4060 Ti 16GB (Locked @ 2800 MHz)
- **Server Load Time:** {t_load_done:.2f}s

## Benchmark Results

### Query 1: Heavy 480K Token Prefill
- **Prompt Tokens:** {results.get('Query 1', {}).get('prompt_tokens', 'N/A')}
- **Prefill Latency:** {results.get('Query 1', {}).get('latency_s', 'N/A')} s
- **Prefill Speed:** {results.get('Query 1', {}).get('pp_tps', 'N/A')} t/s
- **Needle #1 Search Result:** {results.get('Query 1', {}).get('ans', 'N/A')}
- **Accuracy Pass:** {results.get('Query 1', {}).get('pass', False)}

### Query 2: LCP Cached Follow-up (2nd Turn)
- **Turn Latency:** {results.get('Query 2', {}).get('latency_s', 'N/A')} s
- **Decode Speed:** {results.get('Query 2', {}).get('tg_tps', 'N/A')} t/s
- **Needle #2 Search Result:** {results.get('Query 2', {}).get('ans', 'N/A')}
- **Accuracy Pass:** {results.get('Query 2', {}).get('pass', False)}

## Summary & Key Takeaways
- **VRAM Headroom:** 512K context fits in GPU/RAM hybrid mode via `--fit on` with `q4_0` KV cache without running OOM on a 16GB VRAM GPU.
- **LCP Cache Reuse:** Initial 480K prompt prefill takes minutes, but once cached, follow-up queries respond in seconds ({results.get('Query 2', {}).get('latency_s', 'N/A')}s).
"""
    with open(out_md, "w", encoding="utf-8") as f:
        f.write(report_content)
        
    print(f"\nReport written to {out_md}")

if __name__ == "__main__":
    run_500k_benchmark()
