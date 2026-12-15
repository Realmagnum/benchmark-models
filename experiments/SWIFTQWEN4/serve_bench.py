#!/usr/bin/env python3
"""Start one Strata serve profile, run matched probe requests, record evidence.

Usage:
  python serve_bench.py --profile profiles/base-64k.json --control D:/.../terminal \
      --port 18110 --out D:/AI/evidence/.../run-1 --steps steps.json

steps.json: [{"id": "...", "payload": "...json", "repeats": 1, "reasoning_effort": "xhigh"}]
The payload files are OpenAI chat payloads; id/repeats/effort override fields per step.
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


def gpu_sample():
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used,memory.total,utilization.gpu,temperature.gpu",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=10)
        v = [x.strip() for x in out.stdout.strip().split(",")]
        return {"used_mib": int(v[0]), "total_mib": int(v[1]), "util": int(v[2]), "temp_c": int(v[3])}
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True)
    ap.add_argument("--control", required=True)
    ap.add_argument("--port", type=int, default=18110)
    ap.add_argument("--out", required=True)
    ap.add_argument("--steps", required=True)
    ap.add_argument("--load-timeout", type=int, default=1200)
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    profile = json.loads(Path(args.profile).read_text(encoding="utf-8-sig"))
    steps = json.loads(Path(args.steps).read_text(encoding="utf-8-sig"))

    # Point the profile at this experiment's port and log.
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
    meta = {"command": cmd, "profile": profile, "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    (out / "manifest.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    log = open(out / "server.log", "wb")
    proc = subprocess.Popen(cmd, cwd=str(control), env=env, stdout=log, stderr=subprocess.STDOUT)
    samples = []
    stop = threading.Event()

    def sampler():
        while not stop.is_set():
            s = gpu_sample()
            if s:
                samples.append({"t": round(time.time(), 1), **s})
            stop.wait(2.0)

    th = threading.Thread(target=sampler, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{args.port}"
    t0 = time.time()
    health = None
    try:
        while time.time() - t0 < args.load_timeout:
            if proc.poll() is not None:
                raise SystemExit(f"server exited early with {proc.returncode}; see {out/'server.log'}")
            try:
                health = http_json(base + "/health", timeout=5)
                break
            except Exception:
                time.sleep(3)
        if health is None:
            raise SystemExit("server did not become healthy")
        meta["cold_load_s"] = round(time.time() - t0, 1)
        meta["health"] = health
        (out / "manifest.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

        results = []
        for i, step in enumerate(steps):
            payload = json.loads(Path(step["payload"]).read_text(encoding="utf-8-sig"))
            payload.setdefault("stream", True)
            if "model" not in payload:
                payload["model"] = profile.get("model_name")
            if step.get("reasoning_effort"):
                payload["reasoning_effort"] = step["reasoning_effort"]
            if step.get("max_tokens"):
                payload["max_tokens"] = step["max_tokens"]
            for r in range(step.get("repeats", 1)):
                run_dir = out / f"{i + 1:02d}-{step['id']}" / f"r{r + 1}"
                t = time.time()
                res = sse_run(base, payload, run_dir)
                res.update({"step": step["id"], "repeat": r + 1, "wall_s": round(time.time() - t, 1),
                            "prompt_chars": sum(len(m.get("content", "")) for m in payload.get("messages", []))})
                results.append(res)
                print(json.dumps({k: res.get(k) for k in ("step", "repeat", "done", "finish_reason",
                                                          "first_delta_s", "total_s")}, ensure_ascii=True), flush=True)
        summary = {"steps": results, "gpu_peak_mib": max((s["used_mib"] for s in samples), default=None),
                   "gpu_samples": len(samples)}
        (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"gpu_peak_mib": summary["gpu_peak_mib"], "runs": len(results)}))
    finally:
        stop.set()
        try:
            proc.send_signal(signal.CTRL_BREAK_EVENT)
        except Exception:
            pass
        time.sleep(2)
        if proc.poll() is None:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        log.close()
        (out / "gpu_samples.json").write_text(json.dumps(samples), encoding="utf-8")


if __name__ == "__main__":
    main()
