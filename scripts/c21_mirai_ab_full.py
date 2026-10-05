# -*- coding: utf-8 -*-
"""C21: Mirai S Qwen3.8-27B - Baseline vs MTP vs Lookup vs Combo Benchmark."""
import json, time, urllib.request, subprocess, sys
from pathlib import Path

ROOT = Path(r"D:\!Projects\benchmark-models")
SERVER = ROOT / "runtime-mirai" / "build-cu12" / "bin" / "Release" / "llama-server.exe"
MODEL = Path(r"D:\LMStudio\models\alesha-pro\Qwen3.8-27B-S-mirai-GGUF\Qwen3.8-27B-S-mirai.gguf")
OUT_JSON = ROOT / "scripts" / "c21_mirai_full_results.json"
PORT = 18130
BASE = f"http://127.0.0.1:{PORT}"

CODE_SAMPLE = '''class BaseConnectionPool:
    def __init__(self, host: str, port: int, max_connections: int = 10, timeout: float = 30.0):
        self.host = host
        self.port = port
        self.max_connections = max_connections
        self.timeout = timeout
        self.active_connections = 0
        self.idle_connections = []
        self._lock = asyncio.Lock()

    async def acquire(self) -> SocketConnection:
        async with self._lock:
            if self.idle_connections:
                conn = self.idle_connections.pop()
                if not conn.is_closed():
                    return conn
            if self.active_connections < self.max_connections:
                conn = await self._create_connection()
                self.active_connections += 1
                return conn
            raise ConnectionPoolExhaustedError("All pool slots currently in use")

    async def release(self, conn: SocketConnection) -> None:
        async with self._lock:
            if conn.is_closed():
                self.active_connections -= 1
            else:
                self.idle_connections.append(conn)'''

PROMPTS = {
    "Task1_Free_Logic": (
        "Write a clean, production-grade Python implementation of a ThreadSafeMemoryCache "
        "supporting get, set, delete, and cleanup_expired with monotonic clock TTL. "
        "<think>\n</think>\n```python"
    ),
    "Task2_Code_Quoting_Refactor": (
        f"Here is the reference connection pool implementation:\n```python\n{CODE_SAMPLE}\n```\n"
        "Duplicate and extend the exact class above by adding a `health_check_all` async method. "
        "Preserve all existing class definitions, docstrings, variable names, and methods verbatim.\n"
        "<think>\n</think>\n```python\nclass BaseConnectionPool:"
    )
}

CONFIGS = [
    ("M0_Baseline", ["--spec-type", "none"]),
    ("M1_Native_MTP_n3", ["--spec-type", "draft-mtp", "--spec-draft-n-max", "3"]),
    ("M2_Prompt_Lookup", ["--spec-type", "ngram-simple", "--spec-ngram-simple-size-n", "4", "--spec-ngram-simple-size-m", "24"]),
    ("M3_Combo_MTP_Lookup", ["--spec-type", "draft-mtp,ngram-simple", "--spec-draft-n-max", "3", "--spec-ngram-simple-size-n", "4", "--spec-ngram-simple-size-m", "24"]),
    ("M4_Combo_Aggressive", ["--spec-type", "draft-mtp,ngram-simple", "--spec-draft-n-max", "4", "--spec-ngram-simple-size-n", "4", "--spec-ngram-simple-size-m", "32"])
]

def get_gpu():
    try:
        return subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used,memory.free,clocks.current.graphics", "--format=csv,noheader"],
            text=True
        ).strip()
    except Exception as e:
        return str(e)

def wait_ready(timeout=60):
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(f"{BASE}/health", timeout=1) as r:
                if json.load(r).get("status") == "ok":
                    return True
        except Exception:
            time.sleep(1)
    return False

def run_query(prompt, n_predict=220):
    payload = json.dumps({
        "prompt": prompt,
        "n_predict": n_predict,
        "temperature": 0.0,
        "seed": 42
    }).encode("utf-8")
    req = urllib.request.Request(f"{BASE}/completion", data=payload, headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=120) as r:
        res = json.load(r)
    elapsed = time.time() - t0
    timings = res.get("timings", {})
    return {
        "wall_sec": round(elapsed, 2),
        "tg_tps": round(timings.get("predicted_per_second", 0.0), 2),
        "prompt_tps": round(timings.get("prompt_per_second", 0.0), 2),
        "predicted_n": timings.get("predicted_n"),
        "prompt_n": timings.get("prompt_n"),
        "content_head": res.get("content", "")[:120].strip()
    }

def main():
    sys.stdout.reconfigure(encoding="utf-8")
    results = {}
    print(f"Starting C21 Matrix Evaluation across {len(CONFIGS)} configurations...")

    for name, spec_args in CONFIGS:
        print(f"\n[{name}] Launching server with args: {' '.join(spec_args)}")
        cmd = [
            str(SERVER), "-m", str(MODEL), "-c", "16384", "-ngl", "99", "-fa", "on",
            "-np", "1", "-ctk", "q4_0", "-ctv", "q4_0", "--reasoning-budget", "0",
            "--port", str(PORT)
        ] + spec_args
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not wait_ready():
            print(f"[{name}] FAILED to start")
            proc.kill()
            continue
        
        gpu_info = get_gpu()
        cfg_res = {"gpu": gpu_info, "tasks": {}}
        try:
            # Warmup
            run_query("Hello", 5)
            for task_name, prompt in PROMPTS.items():
                print(f"  Testing {task_name}...")
                q_res = run_query(prompt)
                print(f"    -> TG: {q_res['tg_tps']} tok/s (prefill: {q_res['prompt_tps']} tok/s)")
                cfg_res["tasks"][task_name] = q_res
            results[name] = cfg_res
        finally:
            proc.terminate()
            try: proc.wait(5)
            except: proc.kill()
            time.sleep(2)

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\nAll runs complete! Saved to {OUT_JSON}")

if __name__ == "__main__":
    main()
