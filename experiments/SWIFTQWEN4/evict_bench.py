#!/usr/bin/env python3
"""Conversation-cache eviction test: 2 slots in cache, 3 sessions, return to evicted A."""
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

ap = __import__("argparse").ArgumentParser()
ap.add_argument("--profile", required=True)
ap.add_argument("--control", required=True)
ap.add_argument("--port", type=int, default=18110)
ap.add_argument("--out", required=True)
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


def health():
    with urllib.request.urlopen(base + "/health", timeout=5) as r:
        return json.loads(r.read())


try:
    t0 = time.time()
    while time.time() - t0 < 900:
        try:
            health()
            break
        except Exception:
            time.sleep(3)
    a1 = json.loads((HERE / "payloads" / "sc-a1.json").read_text(encoding="utf-8"))
    b1 = json.loads((HERE / "payloads" / "sc-b1.json").read_text(encoding="utf-8"))
    c1 = json.loads((HERE / "payloads" / "sc-c1.json").read_text(encoding="utf-8"))
    res1 = {}
    barrier = threading.Barrier(2)

    def worker(tag, payload):
        barrier.wait()
        res1[tag] = sse_run(base, payload, out / "phase1" / tag)

    ths = [threading.Thread(target=worker, args=("A", a1)), threading.Thread(target=worker, args=("B", b1))]
    for th in ths:
        th.start()
    for th in ths:
        th.join()
    for tag in ("A", "B"):
        r = res1[tag]
        print(json.dumps({"step": f"1-{tag}", "ttft": r.get("first_delta_s"), "total": r.get("total_s"),
                          "cached": (r.get("usage") or {}).get("prompt_tokens_details")}), flush=True)
    r = sse_run(base, c1, out / "phase1" / "C")
    print(json.dumps({"step": "1-C", "ttft": r.get("first_delta_s"), "total": r.get("total_s"),
                      "cached": (r.get("usage") or {}).get("prompt_tokens_details")}), flush=True)

    for tag, src, payload in (("A2", "A", a1),):
        msg = payload["messages"][0]
        ans = (res1[src].get("answer") or "").strip()
        p = {"messages": [msg, {"role": "assistant", "content": ans},
                          {"role": "user", "content": "Какой код доступа указан в самом начале документа? Ответь только код."}],
             "max_tokens": 128, "temperature": 0, "reasoning_effort": "off"}
        r = sse_run(base, p, out / "phase2" / tag)
        print(json.dumps({"step": tag, "ttft": r.get("first_delta_s"), "total": r.get("total_s"),
                          "cached": (r.get("usage") or {}).get("prompt_tokens_details"),
                          "answer": (r.get("answer") or "")[:80]}, ensure_ascii=True), flush=True)
finally:
    time.sleep(1)
    subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    log.close()
