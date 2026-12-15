#!/usr/bin/env python3
"""Two-slot concurrent decode + conversation-cache save/restore correctness.

Phase 1: session A and session B (different documents, unique marks) run long JSON
         generations concurrently on --parallel 2.
Phase 2: return to A, then to B with a follow-up; expect restore from RAM cache and
         answers tied to each session's own document.
"""
import argparse
import json
import os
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

        a1 = json.loads((HERE / "payloads" / "sc-a1.json").read_text(encoding="utf-8"))
        b1 = json.loads((HERE / "payloads" / "sc-b1.json").read_text(encoding="utf-8"))

        res1 = {}
        barrier = threading.Barrier(2)

        def worker(tag, payload):
            barrier.wait()
            res1[tag] = sse_run(base, payload, out / "phase1" / tag)

        threads = [threading.Thread(target=worker, args=("A", a1)), threading.Thread(target=worker, args=("B", b1))]
        start = time.time()
        for th in threads:
            th.start()
        for th in threads:
            th.join()
        wall1 = time.time() - start
        for tag in ("A", "B"):
            r = res1[tag]
            t = r.get("timings") or {}
            print(json.dumps({"phase": 1, "session": tag, "ttft": r.get("first_delta_s"), "total": r.get("total_s"),
                              "usage": r.get("usage"), "timings": t, "finish": r.get("finish_reason")}), flush=True)

        def followup(payload, result, question):
            msg = payload["messages"][0]
            ans = (result.get("answer") or "").strip()
            return {"messages": [msg, {"role": "assistant", "content": ans},
                                 {"role": "user", "content": question}],
                    "max_tokens": 128, "temperature": 0, "reasoning_effort": "off"}

        a2 = followup(a1, res1["A"], "Какой код доступа указан в самом начале документа? Ответь только код.")
        b2 = followup(b1, res1["B"], "Какой код доступа указан в самом начале документа? Ответь только код.")
        res2 = {}
        for tag, payload in (("A", a2), ("B", b2)):
            t = time.perf_counter()
            res2[tag] = sse_run(base, payload, out / "phase2" / tag)
            r = res2[tag]
            print(json.dumps({"phase": 2, "session": tag, "ttft": r.get("first_delta_s"),
                              "total": r.get("total_s"), "usage": r.get("usage"),
                              "answer": (r.get("answer") or "")[:300]}, ensure_ascii=True), flush=True)
            time.sleep(0.5)

        summary = {"wall1_s": round(wall1, 2), "phase1": res1, "phase2": res2}
        (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    finally:
        time.sleep(1)
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        log.close()


if __name__ == "__main__":
    main()
