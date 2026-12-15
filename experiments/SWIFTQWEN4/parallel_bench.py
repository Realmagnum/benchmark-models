#!/usr/bin/env python3
"""Two concurrent sessions on a --parallel 2 Strata profile, with conversation reuse.

Phase 1: two different long-prompt sessions start at the same time (cold).
Phase 2: each session sends a follow-up with its previous turn in history (warm prefix).
"""
import argparse
import json
import os
import signal
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "QWEN4IQ4"))
from sse_capture import run as sse_run  # noqa: E402


def http_json(url, timeout=10):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True)
    ap.add_argument("--control", required=True)
    ap.add_argument("--port", type=int, default=18110)
    ap.add_argument("--out", required=True)
    ap.add_argument("--load-timeout", type=int, default=900)
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    profile = json.loads(Path(args.profile).read_text(encoding="utf-8-sig"))
    profile["host"] = "127.0.0.1"
    profile["port"] = args.port
    profile["log"] = str(out / "engine.log")
    profile["open_browser"] = False
    cfg_path = out / "profile.json"
    cfg_path.write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")

    control = Path(args.control)
    cmd = [sys.executable, "-u", str(control / "serve" / "server.py"), "--engine", "strata",
           "--config", str(cfg_path), "--host", "127.0.0.1", "--port", str(args.port), "--no-api-key"]
    env = dict(os.environ)
    env.setdefault("CUDA_DEVICE_ORDER", "PCI_BUS_ID")
    env.setdefault("STRATA_NO_ARENA_THP", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    log = open(out / "server.log", "wb")
    proc = subprocess.Popen(cmd, cwd=str(control), env=env, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{args.port}"
    t0 = time.time()
    try:
        while time.time() - t0 < args.load_timeout:
            if proc.poll() is not None:
                raise SystemExit(f"server exited early {proc.returncode}")
            try:
                http_json(base + "/health", timeout=5)
                break
            except Exception:
                time.sleep(3)
        else:
            raise SystemExit("not healthy")

        p1a = json.loads((HERE / "payloads" / "p1a.json").read_text(encoding="utf-8"))
        p1b = json.loads((HERE / "payloads" / "p1b.json").read_text(encoding="utf-8"))

        def run_phase(name, items):
            results = {}
            barrier = threading.Barrier(len(items))

            def worker(tag, payload):
                barrier.wait()
                results[tag] = sse_run(base, payload, out / name / tag)

            threads = [threading.Thread(target=worker, args=(tag, pl)) for tag, pl in items]
            start = time.time()
            for th in threads:
                th.start()
            for th in threads:
                th.join()
            wall = time.time() - start
            (out / name / "wall.json").write_text(json.dumps({"wall_s": round(wall, 2)}), encoding="utf-8")
            return results, wall

        r1, wall1 = run_phase("phase1", [("A", p1a), ("B", p1b)])
        for tag, r in r1.items():
            print(json.dumps({"phase": 1, "session": tag, "ttft": r["first_delta_s"], "total": r["total_s"],
                              "usage": r["usage"], "finish": r["finish_reason"]}), flush=True)

        def followup(payload, result):
            msg = payload["messages"][0]
            ans = (result.get("answer") or "").strip()
            return {"messages": [msg, {"role": "assistant", "content": ans},
                                 {"role": "user", "content": "Уточни одним предложением главный вывод по документу."}],
                    "max_tokens": 256, "temperature": 0, "reasoning_effort": "off"}

        f2a = followup(p1a, r1["A"])
        f2b = followup(p1b, r1["B"])
        r2, wall2 = run_phase("phase2", [("A", f2a), ("B", f2b)])
        for tag, r in r2.items():
            print(json.dumps({"phase": 2, "session": tag, "ttft": r["first_delta_s"], "total": r["total_s"],
                              "usage": r["usage"], "finish": r["finish_reason"]}), flush=True)

        summary = {"wall1_s": round(wall1, 2), "wall2_s": round(wall2, 2), "phase1": r1, "phase2": r2}
        (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    finally:
        time.sleep(1)
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        log.close()


if __name__ == "__main__":
    main()
