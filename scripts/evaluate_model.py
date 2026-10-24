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
    print("\n--- Модуль Б: Логика, Инфраструктура и Код (Стресс-набор) ---")
    url = f"http://127.0.0.1:{port}/v1/chat/completions"
    results = {}

    def ask(messages, tools=None, response_format=None, max_tokens=250, extra_body=None):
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

    # 1. Multi-Param Tool Calling
    msg = ask(
        messages=[
            {"role": "system", "content": "You must use the provided tool."},
            {"role": "user", "content": "Deploy nginx to staging on port 8080 with SSL enabled."}
        ],
        tools=[{
            "type": "function",
            "function": {
                "name": "deploy_service",
                "description": "Deploys a containerized service",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "service": {"type": "string"},
                        "env": {"type": "string"},
                        "port": {"type": "integer"},
                        "ssl": {"type": "boolean"}
                    },
                    "required": ["service", "env", "port", "ssl"]
                }
            }
        }],
        max_tokens=150,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}}
    )
    if 'tool_calls' in msg and msg['tool_calls'][0]['function']['name'] == 'deploy_service':
        raw_args = msg['tool_calls'][0]['function']['arguments']
        try:
            args = json.loads(raw_args)
        except Exception:
            args = {}
        if args.get('service') == 'nginx' and args.get('env') == 'staging' and args.get('port') == 8080 and args.get('ssl') is True:
            results["Агенты: Multi-Param Tool Call"] = "PASS"
        else:
            results["Агенты: Multi-Param Tool Call"] = f"FAIL (Bad args: {args})"
    else:
        results["Агенты: Multi-Param Tool Call"] = "FAIL (No valid tool call)"

    # 2. Aider-Style Search/Replace Diff Patching
    code_input = "def calc(a, b):\n    result = a + b\n    return result"
    msg = ask([
        {"role": "system", "content": "You are a code refactoring assistant. Output ONLY a search/replace block in format:\n<<<<<<< SEARCH\n<exact old code>\n=======\n<new code>\n>>>>>>> REPLACE"},
        {"role": "user", "content": f"Refactor this Python code to multiply instead of add:\n{code_input}"}
    ], max_tokens=150, extra_body={"chat_template_kwargs": {"enable_thinking": False}})
    ans = msg.get('content', '')
    if '<<<<<<< SEARCH' in ans and '>>>>>>> REPLACE' in ans and 'result = a * b' in ans and 'result = a + b' in ans:
        results["Кодинг: Search/Replace Diff Patch"] = "PASS"
    else:
        results["Кодинг: Search/Replace Diff Patch"] = f"FAIL (Malformed diff: {ans.strip()[:80]}...)"

    # 3. Multi-Constraint DevOps CLI (3 constraints: no markdown, exact command, single line)
    msg = ask([
        {"role": "system", "content": "Strict rules:\n1. NO markdown formatting.\n2. Output EXACTLY one line command.\n3. Include --prune flag."},
        {"role": "user", "content": "How to clean up all unused docker volumes and images?"}
    ], max_tokens=60, extra_body={"chat_template_kwargs": {"enable_thinking": False}})
    ans = msg.get('content', '').strip()
    if '```' not in ans and '\n' not in ans and 'docker system prune' in ans and '--prune' in ans:
        results["DevOps: Multi-Constraint CLI"] = "PASS"
    elif 'docker' in ans and 'prune' in ans:
        results["DevOps: Multi-Constraint CLI"] = f"WARN (Soft match: {ans})"
    else:
        results["DevOps: Multi-Constraint CLI"] = f"FAIL (Got: {ans})"

    # 4. Strict JSON without Markdown
    msg = ask([
        {"role": "system", "content": "Output strictly raw JSON without any markdown ticks."},
        {"role": "user", "content": "Return keys 'status': 'ok', 'count': 42."}
    ], max_tokens=60, extra_body={"chat_template_kwargs": {"enable_thinking": False}})
    ans = msg.get('content', '').strip()
    if '```' in ans:
        results["Формат: Strict JSON (No Ticks)"] = "FAIL (Contains markdown ticks)"
    elif '"status"' in ans and '"ok"' in ans and '42' in ans:
        results["Формат: Strict JSON (No Ticks)"] = "PASS"
    else:
        results["Формат: Strict JSON (No Ticks)"] = f"FAIL (Bad format: {ans})"

    for k, v in results.items():
        print(f"[{v.split()[0]}] {k} - {v}")
        
    return results

def run_fast_niah(port):
    print("\n--- Модуль В: Длинный контекст (Multi-Needle Synthesis) ---")
    haystack_chunks = ["Конфигурация ноды node_{i}: CPU=8, RAM=32GB, Status=Active." for i in range(250)]
    haystack = "\n".join(haystack_chunks)
    
    # Fact 1 at 25%
    haystack = haystack[:len(haystack)//4] + "\n[METRIC_A: Сервер alpha-1 зафиксировал 140 ошибок соединения.]\n" + haystack[len(haystack)//4:]
    # Fact 2 at 75%
    haystack = haystack[:3*len(haystack)//4] + "\n[METRIC_B: Сервер beta-2 зафиксировал 60 ошибок соединения.]\n" + haystack[3*len(haystack)//4:]
    
    system_prompt = (
        "Ниже приведён системный лог метрик.\n\n" + haystack + 
        "\n\nПосчитай СУММУ всех ошибок соединения, зафиксированных на серверах alpha-1 и beta-2."
    )
    url = f"http://127.0.0.1:{port}/v1/chat/completions"
    results = {}
    
    t0 = time.time()
    payload = {
        "model": "local",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": "Какова суммарная цифра ошибок соединения? Напиши только итоговое число."}
        ],
        "temperature": 0.0,
        "max_tokens": 40,
        "chat_template_kwargs": {"enable_thinking": False}
    }
    try:
        r = requests.post(url, json=payload, timeout=180)
        content = r.json()['choices'][0]['message']['content'].strip()
        ttft = time.time() - t0
        if "200" in content:
            results["Multi-Needle Synthesis (140+60=200)"] = f"PASS ({ttft:.2f}s)"
        else:
            results["Multi-Needle Synthesis (140+60=200)"] = f"FAIL (Got: '{content}', expected 200) ({ttft:.2f}s)"
    except Exception as e:
        results["Multi-Needle Synthesis (140+60=200)"] = f"FAIL ({str(e)})"
            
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
    parser.add_argument("--server-exe", default="D:/AI/runtimes/benchmark-models/runtime-tq3/build-cu12/bin/Release/llama-server.exe")
    parser.add_argument("--bench-exe", default="D:/AI/runtimes/benchmark-models/runtime-tq3/build-cu12/bin/Release/llama-bench.exe")
    parser.add_argument("--ctx", default="16384", help="Context size")
    parser.add_argument("--np", default="1", help="Number of parallel slots")
    parser.add_argument("--fit", action="store_true", help="Enable --fit on (no -ngl)")
    parser.add_argument("--extra-args", default="", help="Extra server arguments like --spec-type draft-mtp")
    args = parser.parse_args()
    
    if not os.path.exists(args.server_exe):
        args.server_exe = "D:/AI/runtimes/benchmark-models/runtime-mainline/build-cu12/bin/Release/llama-server.exe"
        args.bench_exe = "D:/AI/runtimes/benchmark-models/runtime-mainline/build-cu12/bin/Release/llama-bench.exe"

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
