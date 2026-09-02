import os
import subprocess
import time
import requests
import json
import argparse
import socket

def find_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        return s.getsockname()[1]

def wait_for_server(port, timeout=180):
    start = time.time()
    url = f"http://127.0.0.1:{port}/v1/models"
    while time.time() - start < timeout:
        try:
            r = requests.get(url, timeout=2)
            if r.status_code == 200:
                return True
        except:
            time.sleep(1)
    return False

def run_logic_tests(port):
    print("\n--- Модуль Б: Логика, Инфраструктура и Код ---")
    url = f"http://127.0.0.1:{port}/v1/chat/completions"
    results = {}

    def ask(messages, tools=None, response_format=None, max_tokens=150, extra_body=None):
        payload = {"model": "local", "messages": messages, "temperature": 0.0, "max_tokens": max_tokens}
        if tools: payload["tools"] = tools
        if response_format: payload["response_format"] = response_format
        body = dict(payload)
        if extra_body:
            body.update(extra_body)
        
        try:
            r = requests.post(url, json=body, timeout=40)
            return r.json()['choices'][0]['message']
        except Exception as e:
            return {"error": str(e)}

    # 1. Tool Calling Strictness
    msg = ask(
        messages=[
            {"role": "system", "content": "You must use the provided tools to restart the container."},
            {"role": "user", "content": "Restart the web-app container."}
        ],
        tools=[{
            "type": "function",
            "function": {
                "name": "docker_restart",
                "description": "Restarts a docker container",
                "parameters": {"type": "object", "properties": {"container_name": {"type": "string"}}, "required": ["container_name"]}
            }
        }],
        max_tokens=120,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}}
    )
    if 'tool_calls' in msg and msg['tool_calls'][0]['function']['name'] == 'docker_restart':
        raw_args = msg['tool_calls'][0]['function']['arguments']
        try:
            args = json.loads(raw_args)
        except json.JSONDecodeError:
            try:
                args = json.loads(raw_args.replace("'", '"'))
            except Exception:
                args = {"raw": raw_args}
        results["Агенты: Tool Calling"] = "PASS" if args.get('container_name') == 'web-app' else f"FAIL (Bad args: {args})"
    else:
        results["Агенты: Tool Calling"] = "FAIL (No tool call detected)"

    # 2. DevOps & Russian (Docker compose patching)
    msg = ask([
        {"role": "system", "content": "Ты DevOps инженер. Отвечай только кодом YAML, без пояснений."},
        {"role": "user", "content": "Добавь в этот docker-compose.yaml сервис redis на порту 6379:\nversion: '3'\nservices:\n  web:\n    image: nginx"}
    ], max_tokens=200, extra_body={"chat_template_kwargs": {"enable_thinking": False}})
    ans = msg.get('content', '')
    if 'redis:' in ans.lower() and '6379' in ans:
        results["DevOps: Docker Compose (RU)"] = "PASS"
    else:
        results["DevOps: Docker Compose (RU)"] = "FAIL (Missing redis or port)"

    # 3. CLI & Command Strictness
    msg = ask([
        {"role": "system", "content": "Отвечай ТОЛЬКО командой, без приветствий и форматирования."},
        {"role": "user", "content": "Как в git отменить последний коммит, оставив изменения в рабочей директории?"}
    ], max_tokens=60, extra_body={"chat_template_kwargs": {"enable_thinking": False}})
    ans = msg.get('content', '').strip().replace('`', '')
    if 'git reset --soft HEAD~1' in ans or 'git reset --soft HEAD^' in ans:
        results["DevOps: Git CLI Exact Match"] = "PASS"
    else:
        results["DevOps: Git CLI Exact Match"] = f"FAIL (Got: {ans})"

    # 4. Python Coding & Error Handling
    msg = ask([
        {"role": "system", "content": "You are a Python backend developer."},
        {"role": "user", "content": "Write a Python function `read_config` that reads 'config.json', parses it, and wraps it in a try-except block returning an empty dict on FileNotFoundError."}
    ], max_tokens=220, extra_body={"chat_template_kwargs": {"enable_thinking": False}})
    ans = msg.get('content', '')
    if 'def read_config' in ans and 'json.load' in ans and 'except FileNotFoundError' in ans:
        results["Кодинг: Python Try-Except"] = "PASS"
    else:
        results["Кодинг: Python Try-Except"] = "FAIL (Missing logic components)"

    # 5. Markdown/JSON Leakage (common issue in Q2/Q3 quants)
    msg = ask(
        messages=[
            {"role": "system", "content": "Output strictly raw JSON without any markdown formatting like ```json."},
            {"role": "user", "content": "Output key 'status' with value 'ok'."}
        ]
    )
    ans = msg.get('content', '')
    if '```' in ans:
        results["Формат: Strict JSON (No Markdown)"] = "FAIL (Leaked markdown ticks)"
    elif '"status"' in ans and '"ok"' in ans:
        results["Формат: Strict JSON (No Markdown)"] = "PASS"
    else:
        results["Формат: Strict JSON (No Markdown)"] = "FAIL (Bad JSON)"

    for k, v in results.items():
        print(f"[{v.split()[0]}] {k} - {v}")
        
    return results

def run_fast_niah(port):
    print("\n--- Модуль В: Длинный контекст (Fast LCP-NIAH) ---")
    # Smaller but still meaningful haystack for fast validation
    haystack_chunks = ["Конфигурация сервиса service_{i}: стандартный IP, порты 80/443." for i in range(300)]
    haystack = "\n".join(haystack_chunks)
    
    haystack = haystack[:len(haystack)//4] + "\n[ALERT: Пароль бэкапа БД: 'SuperSecret123!']\n" + haystack[len(haystack)//4:]
    haystack = haystack[:3*len(haystack)//4] + "\n[CRITICAL: Новый порт Redis healthcheck: 6380]\n" + haystack[3*len(haystack)//4:]
    
    system_prompt = (
        "Ниже приведён лог системы. Отвечай на вопросы по логу максимально кратко, "
        "только фактом, без пояснений.\n\n" + haystack
    )
    url = f"http://127.0.0.1:{port}/v1/chat/completions"
    results = {}
    
    questions = [
        ("Какой пароль бэкапа БД?", "SuperSecret123!"),
        ("Какой новый порт Redis healthcheck?", "6380")
    ]
    
    for idx, (q, expected) in enumerate(questions):
        t0 = time.time()
        payload = {
            "model": "local",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": q}
            ],
            "temperature": 0.0,
            "max_tokens": 40,
            "chat_template_kwargs": {"enable_thinking": False}
        }
        try:
            r = requests.post(url, json=payload, timeout=180)
            content = r.json()['choices'][0]['message']['content']
            ttft = time.time() - t0
            if expected.lower() in content.lower():
                results[f"Needle {idx+1}"] = f"PASS ({ttft:.2f}s)"
            else:
                results[f"Needle {idx+1}"] = f"FAIL (Got: {content.strip()}) ({ttft:.2f}s)"
        except Exception as e:
            results[f"Needle {idx+1}"] = f"FAIL ({str(e)})"
            
    for k, v in results.items():
        print(f"[{v.split()[0]}] {k} - {v}")
        
    return results

def run_bench(model_path, llama_bench_exe):
    print("\n--- Модуль А: Физика (Speed & VRAM) ---")
    cmd = [llama_bench_exe, "-m", model_path, "-ngl", "99", "-fa", "on", "-t", "8", "-p", "512", "-n", "128", "-r", "1", "--output", "md"]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        print(res.stdout)
        return res.stdout
    except Exception as e:
        return str(e)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--server-exe", default="D:/!Projects/benchmark-models/runtime-tq3/build-cu12/bin/Release/llama-server.exe")
    parser.add_argument("--bench-exe", default="D:/!Projects/benchmark-models/runtime-tq3/build-cu12/bin/Release/llama-bench.exe")
    parser.add_argument("--ctx", default="16384", help="Context size")
    parser.add_argument("--np", default="1", help="Number of parallel slots")
    parser.add_argument("--fit", action="store_true", help="Enable --fit on (no -ngl)")
    parser.add_argument("--extra-args", default="", help="Extra server arguments like --spec-type draft-mtp")
    args = parser.parse_args()
    
    if not os.path.exists(args.server_exe):
        args.server_exe = "D:/!Projects/benchmark-models/runtime-mainline/build-cu12/bin/Release/llama-server.exe"
        args.bench_exe = "D:/!Projects/benchmark-models/runtime-mainline/build-cu12/bin/Release/llama-bench.exe"

    port = find_free_port()
    print(f"Starting server on port {port}...")
    
    server_cmd = [
        args.server_exe, 
        "-m", args.model, 
        "-c", args.ctx, 
        "--port", str(port), 
        "-fa", "on", 
        "-np", args.np, 
        "--alias", "local"
    ]
    
    if args.fit:
        server_cmd.extend(["--fit", "on"])
    else:
        server_cmd.extend(["-ngl", "99"])
        
    if args.extra_args:
        import shlex
        server_cmd.extend(shlex.split(args.extra_args))
    process = subprocess.Popen(server_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    
    try:
        if wait_for_server(port):
            run_logic_tests(port)
            run_fast_niah(port)
        else:
            print("Server failed to start within timeout.")
    finally:
        process.terminate()
        process.wait()
        
    run_bench(args.model, args.bench_exe)
    print("\n--- SUMMARY DONE ---")
