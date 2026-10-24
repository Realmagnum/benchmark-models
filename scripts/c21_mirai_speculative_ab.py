# -*- coding: utf-8 -*-
"""C21: Mirai S Qwen3.8-27B - Baseline vs MTP vs Lookup vs Combo on RTX 4060 Ti."""
import json, os, subprocess, sys, time, urllib.request
from pathlib import Path

ROOT = Path(r"D:\!Projects\benchmark-models")
OUT_JSON = ROOT / "scripts" / "c21_mirai_results.json"
SERVER = Path(r"D:\AI\runtimes\runtime-mirai\build-cu12\bin\Release\llama-server.exe")
MODEL = Path(r"D:\AI\models\hf\alesha-pro\Qwen3.8-27B-S-mirai-GGUF\Qwen3.8-27B-S-mirai.gguf")
PORT = 18125
BASE = f"http://127.0.0.1:{PORT}"

PROMPT_FREE = (
    "Write a Python class `TokenBucketRateLimiter` with thread safety using RLock, "
    "leaky bucket rate limiting, and comprehensive docstrings explaining the mathematical time decay."
)

PROMPT_REFACTOR = '''Here is a Python database repository implementation:

class BaseUserRepository:
    def __init__(self, db_session, cache_client, metric_registry):
        self.db = db_session
        self.cache = cache_client
        self.metrics = metric_registry
        self.logger = logging.getLogger(self.__class__.__name__)

    def get_user_by_id(self, user_id: str) -> Optional[UserRecord]:
        cache_key = f"user:profile:{user_id}"
        cached = self.cache.get(cache_key)
        if cached is not None:
            self.metrics.increment("cache.hit")
            return UserRecord.from_json(cached)
        self.metrics.increment("cache.miss")
        row = self.db.query(UserModel).filter(UserModel.id == user_id).first()
        if not row:
            return None
        record = UserRecord.from_orm(row)
        self.cache.set(cache_key, record.to_json(), ttl=3600)
        return record

    def update_user_status(self, user_id: str, new_status: str) -> bool:
        cache_key = f"user:profile:{user_id}"
        user = self.db.query(UserModel).filter(UserModel.id == user_id).first()
        if not user:
            return False
        user.status = new_status
        self.db.commit()
        self.cache.delete(cache_key)
        self.metrics.increment("user.status_updated")
        return True

Please refactor this repository to add async support (`async def`), replace `UserModel` queries with async SQLAlchemy 2.0 select statements (`select(UserModel).where(...)`), and keep the exact same logging, cache keys, metric names, and class structure.'''

TESTS = [
    ("free_generation", PROMPT_FREE, 250),
    ("refactoring_lookup", PROMPT_REFACTOR, 350)
]

def get_gpu():
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used,memory.free,clocks.current.graphics", "--format=csv,noheader"],
            text=True
        ).strip()
        return out
    except Exception as e:
        return str(e)

def wait_health(timeout=180):
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(f"{BASE}/health", timeout=3) as resp:
                data = json.load(resp)
                if data.get("status") == "ok":
                    return True
        except Exception:
            time.sleep(2)
    return False

def run_completion(prompt, max_tokens):
    payload = json.dumps({
        "prompt": prompt,
        "n_predict": max_tokens,
        "temperature": 0.0,
        "seed": 42,
        "cache_prompt": False
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE}/completion",
        data=payload,
        headers={"Content-Type": "application/json"}
    )
    started = time.time()
    with urllib.request.urlopen(req, timeout=300) as resp:
        res = json.load(resp)
    elapsed = time.time() - started
    timings = res.get("timings", {})
    return {
        "wall_sec": round(elapsed, 2),
        "predicted_n": timings.get("predicted_n"),
        "predicted_per_second": round(timings.get("predicted_per_second", 0.0), 2),
        "prompt_n": timings.get("prompt_n"),
        "prompt_per_second": round(timings.get("prompt_per_second", 0.0), 2),
        "draft_acceptance": timings.get("draft_acceptance"),
        "content_preview": res.get("content", "")[:200]
    }

def stop_process(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(5)

def evaluate_config(name, extra_args):
    print(f"=== Starting configuration: {name} ===")
    log_file = ROOT / "scripts" / f"c21_{name}.log"
    args = [
        str(SERVER),
        "-m", str(MODEL),
        "-c", "16384",
        "-ngl", "99",
        "-fa", "on",
        "-np", "1",
        "-ctk", "q4_0",
        "-ctv", "q4_0",
        "-b", "1024",
        "-ub", "512",
        "--host", "127.0.0.1",
        "--port", str(PORT)
    ] + extra_args

    with open(log_file, "w", encoding="utf-8") as lf:
        proc = subprocess.Popen(args, stdout=lf, stderr=subprocess.STDOUT)
    
    if not wait_health():
        stop_process(proc)
        print(f"FAILED to start {name}. Check {log_file}")
        return {"name": name, "error": "startup_failed"}

    gpu_start = get_gpu()
    results = {}
    try:
        # Warmup
        print(f"[{name}] Warming up...")
        run_completion("Hello, world!", 10)
        
        for task_name, prompt, max_toks in TESTS:
            print(f"[{name}] Running {task_name}...")
            # 2 runs each to verify consistency
            runs = []
            for i in range(2):
                res = run_completion(prompt, max_toks)
                runs.append(res)
                print(f"  Run {i+1}: {res['predicted_per_second']} tok/s (prefill: {res['prompt_per_second']} tok/s)")
            best_run = max(runs, key=lambda r: r['predicted_per_second'])
            results[task_name] = {
                "runs": runs,
                "best_tg_tps": best_run['predicted_per_second'],
                "prompt_tps": best_run['prompt_per_second'],
                "draft_acceptance": best_run.get('draft_acceptance')
            }
    finally:
        stop_process(proc)
        time.sleep(2)

    return {
        "name": name,
        "gpu_state": gpu_start,
        "results": results
    }

def main():
    sys.stdout.reconfigure(encoding="utf-8")
    configs = [
        ("M0_baseline", ["--spec-type", "none"]),
        ("M1_mtp_n3", ["--spec-type", "draft-mtp", "--spec-draft-n-max", "3"]),
        ("M2_lookup", ["--spec-type", "ngram-simple", "--spec-ngram-simple-size-n", "8", "--spec-ngram-simple-size-m", "32"]),
        ("M3_combo", ["--spec-type", "draft-mtp,ngram-simple", "--spec-draft-n-max", "3", "--spec-ngram-simple-size-n", "8", "--spec-ngram-simple-size-m", "32"])
    ]

    all_data = []
    for name, extra_args in configs:
        res = evaluate_config(name, extra_args)
        all_data.append(res)
        time.sleep(3)

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(all_data, f, indent=2, ensure_ascii=False)
    print(f"All benchmarks completed. Results written to {OUT_JSON}")

if __name__ == "__main__":
    main()
