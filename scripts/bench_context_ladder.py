# -*- coding: utf-8 -*-
"""
Mirai-S Context-Ladder Benchmark (32k, 64k, 128k, 170k)
Evaluates generation speed (tok/s), prefill throughput, acceptance rate, and VRAM
across Free Logic and Refactoring/Agentic tasks.
"""

import os, sys, time, json, urllib.request, subprocess
from pathlib import Path

PORT = 11200
BASE = f"http://127.0.0.1:{PORT}"
SCRIPTS_DIR = Path(r"D:\!Projects\benchmark-models\scripts")
OUT_JSON = SCRIPTS_DIR / "bench_context_ladder.json"
OUT_LOG = SCRIPTS_DIR / "bench_context_ladder.log"
SPAWN_SCRIPT = SCRIPTS_DIR / "spawn_cim_190k.ps1"

TARGET_STEPS = [32768, 65536, 131072, 170000]

REFACTOR_TARGET_CODE = '''class AgentWorkflowEngine:
    """Core runtime engine for orchestrating autonomous agent steps, memory checkpoints, and tool dispatches."""
    def __init__(self, tenant_id: str, session_id: str, max_depth: int = 5, timeout: float = 120.0):
        self.tenant_id = tenant_id
        self.session_id = session_id
        self.max_depth = max_depth
        self.timeout = timeout
        self.step_counter = 0
        self.is_active = True
        self.state_store = {}
        self.execution_trace = []
        self._lock = None

    async def initialize_pipeline(self, initial_state: dict) -> bool:
        self.state_store = dict(initial_state)
        self.execution_trace.append({"event": "pipeline_init", "ts": time.time()})
        return True

    async def dispatch_tool_call(self, tool_name: str, arguments: dict) -> dict:
        self.step_counter += 1
        if self.step_counter > self.max_depth:
            raise RecursionError(f"Maximum step depth {self.max_depth} exceeded in session {self.session_id}")
        record = {"tool": tool_name, "args": arguments, "step": self.step_counter, "timestamp": time.time()}
        self.execution_trace.append(record)
        return {"status": "dispatched", "step": self.step_counter}

    async def commit_checkpoint(self, checkpoint_id: str) -> None:
        self.execution_trace.append({"event": "checkpoint_saved", "cid": checkpoint_id})

    async def shutdown(self) -> None:
        self.is_active = False
'''

SYNTH_CODE_BLOCKS = [
    '''def async_sliding_window_limiter(key: str, window_seconds: int, max_requests: int, storage_adapter):
    now = time.time()
    cutoff = now - window_seconds
    storage_adapter.zremrangebyscore(key, 0, cutoff)
    current_count = storage_adapter.zcard(key)
    if current_count >= max_requests:
        return False, window_seconds - (now - storage_adapter.zrange(key, 0, 0, withscores=True)[0][1])
    storage_adapter.zadd(key, {str(now): now})
    storage_adapter.expire(key, window_seconds)
    return True, 0
''',
    '''class DistributedPriorityLock:
    def __init__(self, resource_id: str, lock_ttl_ms: int = 5000):
        self.resource_id = resource_id
        self.lock_ttl_ms = lock_ttl_ms
        self.lock_token = None
        self._fencing_token = 0

    async def acquire_with_fencing(self, priority: int = 0) -> int:
        self._fencing_token += 1
        return self._fencing_token

    async def release_with_validation(self, fencing_token: int) -> bool:
        return fencing_token == self._fencing_token
''',
    '''async def stream_event_demux(source_generator, buffer_size: int = 1024, filter_predicate = None):
    queue = asyncio.Queue(maxsize=buffer_size)
    async for chunk in source_generator:
        if filter_predicate is None or filter_predicate(chunk):
            await queue.put(chunk)
    await queue.put(None)
    return queue
''',
    '''class AdaptiveBackoffController:
    def __init__(self, base_delay: float = 0.5, max_delay: float = 30.0, jitter_factor: float = 0.2):
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.jitter_factor = jitter_factor
        self.attempts = 0

    def calculate_next_interval(self) -> float:
        delay = min(self.max_delay, self.base_delay * (2 ** self.attempts))
        jitter = delay * self.jitter_factor * (random.random() * 2 - 1)
        self.attempts += 1
        return max(0.01, delay + jitter)
'''
]

def log(msg):
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    with open(OUT_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")

def get_gpu_info():
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used,memory.total,utilization.gpu,temperature.gpu,power.draw", "--format=csv,noheader"],
            text=True
        ).strip()
        parts = [p.strip() for p in out.split(",")]
        return {
            "vram_used": parts[0],
            "vram_total": parts[1],
            "utilization": parts[2],
            "temp_c": parts[3],
            "power_w": parts[4]
        }
    except Exception as e:
        return {"error": str(e)}

def restart_server():
    log("Restarting llama-server via spawn_cim_190k.ps1...")
    subprocess.run(["powershell", "-Command", "Stop-Process -Name 'llama-server' -Force -ErrorAction SilentlyContinue"], check=False)
    time.sleep(3)
    subprocess.run(["powershell", "-File", str(SPAWN_SCRIPT)], check=True)
    for i in range(40):
        time.sleep(1)
        try:
            with urllib.request.urlopen(f"{BASE}/health", timeout=1) as r:
                data = json.load(r)
                if data.get("status") == "ok":
                    log(f"Server ready in {i+1}s")
                    return True
        except Exception:
            pass
    raise RuntimeError("Failed to start llama-server within timeout")

def build_context(target_tokens, is_refactor=False):
    log(f"Building context for ~{target_tokens} tokens (is_refactor={is_refactor})...")
    chunk = "\n".join(SYNTH_CODE_BLOCKS)
    tokens_per_chunk = 300
    repeats = int(target_tokens / tokens_per_chunk) + 1
    
    parts = []
    if is_refactor:
        parts.append("# === TARGET CODEBASE MODULE ===\n" + REFACTOR_TARGET_CODE + "\n# ================================\n")
    
    for i in range(repeats):
        parts.append(f"# Module {i+1}: Background runtime logic\n" + chunk)
    
    full_text = "\n\n".join(parts)
    # Approx 3.4 chars per token for code/text
    approx_chars = int(target_tokens * 3.4)
    if len(full_text) > approx_chars:
        full_text = full_text[:approx_chars]
        
    return full_text

def execute_completion(prompt, n_predict=150):
    payload = json.dumps({
        "prompt": prompt,
        "n_predict": n_predict,
        "temperature": 0.0,
        "seed": 42,
        "stream": False
    }).encode("utf-8")
    
    req = urllib.request.Request(f"{BASE}/completion", data=payload, headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=1200) as r:
        res = json.load(r)
    elapsed = time.time() - t0
    
    timings = res.get("timings", {})
    draft_n = timings.get("draft_n", 0)
    draft_n_accepted = timings.get("draft_n_accepted", 0)
    acc_rate = round(draft_n_accepted / max(1, draft_n), 3) if draft_n > 0 else 0.0
    
    return {
        "wall_seconds": round(elapsed, 2),
        "prompt_tokens": timings.get("prompt_n", 0),
        "prompt_ms": round(timings.get("prompt_ms", 0), 2),
        "prompt_tps": round(timings.get("prompt_per_second", 0.0), 2),
        "predicted_tokens": timings.get("predicted_n", 0),
        "predicted_ms": round(timings.get("predicted_ms", 0), 2),
        "predicted_tps": round(timings.get("predicted_per_second", 0.0), 2),
        "draft_n": draft_n,
        "draft_n_accepted": draft_n_accepted,
        "draft_acceptance_rate": acc_rate,
        "sample_content": res.get("content", "")[:120].strip()
    }

def main():
    sys.stdout.reconfigure(encoding="utf-8")
    log("=== STARTING MIRAI-S CONTEXT LADDER BENCHMARK ===")
    results = {}
    if OUT_JSON.exists():
        try:
            with open(OUT_JSON, "r", encoding="utf-8") as f:
                results = json.load(f)
        except Exception:
            results = {}

    for step in TARGET_STEPS:
        step_key = f"{step // 1024}k"
        if step_key not in results:
            results[step_key] = {}
        
        log(f"\n>>> STEP {step_key} ({step} target tokens) <<<")
        
        # 1. Free Logic Task
        if "Free_Logic" not in results[step_key]:
            log(f"[{step_key}] Running Task: Free_Logic...")
            restart_server()
            context = build_context(step, is_refactor=False)
            prompt = (
                context +
                "\n\n" +
                "Task: Write a clean, high-performance, non-blocking asynchronous priority queue in Python " +
                "with thread-safe worker pools, task cancellation, exponential backoff retries, and latency tracking. " +
                "Implement all classes and methods completely from scratch without placeholder comments.\n" +
                "<think>\n</think>\n```python\nclass AsyncPriorityWorkerPool:"
            )
            res = execute_completion(prompt, n_predict=150)
            res["gpu"] = get_gpu_info()
            log(f"[{step_key} Free_Logic] -> TG: {res['predicted_tps']} tok/s (prefill: {res['prompt_tps']} tok/s across {res['prompt_tokens']} tokens, accept: {res['draft_acceptance_rate']})")
            results[step_key]["Free_Logic"] = res
            with open(OUT_JSON, "w", encoding="utf-8") as f:
                json.dump(results, f, indent=2, ensure_ascii=False)
        else:
            log(f"[{step_key}] Free_Logic already completed. Skipping.")
            
        # 2. Refactor / Agentic Task
        if "Refactor_Agentic" not in results[step_key]:
            log(f"[{step_key}] Running Task: Refactor_Agentic...")
            restart_server()
            context = build_context(step, is_refactor=True)
            prompt = (
                context +
                "\n\n" +
                "Task: Refactor and extend the `AgentWorkflowEngine` class defined above in the codebase. " +
                "Add an asynchronous idempotent retry decorator with exponential jitter and telemetry instrumentation. " +
                "Preserve all existing class attributes, methods, method signatures, docstrings, and variable naming verbatim.\n" +
                "<think>\n</think>\n```python\nclass AgentWorkflowEngine:"
            )
            res = execute_completion(prompt, n_predict=150)
            res["gpu"] = get_gpu_info()
            log(f"[{step_key} Refactor_Agentic] -> TG: {res['predicted_tps']} tok/s (prefill: {res['prompt_tps']} tok/s across {res['prompt_tokens']} tokens, accept: {res['draft_acceptance_rate']})")
            results[step_key]["Refactor_Agentic"] = res
            with open(OUT_JSON, "w", encoding="utf-8") as f:
                json.dump(results, f, indent=2, ensure_ascii=False)
        else:
            log(f"[{step_key}] Refactor_Agentic already completed. Skipping.")

    log("=== BENCHMARK COMPLETED SUCCESSFULLY ===")

if __name__ == "__main__":
    main()
