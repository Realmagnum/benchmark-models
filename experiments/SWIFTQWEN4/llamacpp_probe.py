#!/usr/bin/env python3
"""Run one llama.cpp server command from llama-swap config and probe it.

  python llamacpp_probe.py --config D:/!Projects/llama-swap/config.yaml \
      --model-id "qwen4-35b-a3b*llamacpp-iq2-xxs-mtp4-1slot*256k" \
      --port 18111 --out <dir> --payload payloads/retrieval-64k.json [--extra "-ub 1024"]
"""
import argparse
import json
import shlex
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "QWEN4IQ4"))
from sse_capture import run as sse_run  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--model-id", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--payload", required=True)
    ap.add_argument("--extra", default="")
    ap.add_argument("--load-timeout", type=int, default=1200)
    args = ap.parse_args()

    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    cmd = str(cfg["models"][args.model_id]["cmd"]).replace("${PORT}", str(args.port))
    argv = shlex.split(cmd, posix=True) + shlex.split(args.extra, posix=True)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    (out / "command.json").write_text(json.dumps({"argv": argv, "extra": args.extra}, indent=2), encoding="utf-8")
    log = open(out / "server.log", "wb")
    proc = subprocess.Popen(argv, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{args.port}"
    t0 = time.time()
    try:
        while time.time() - t0 < args.load_timeout:
            if proc.poll() is not None:
                raise SystemExit(f"server exited {proc.returncode}")
            try:
                with urllib.request.urlopen(base + "/health", timeout=5) as r:
                    if r.status == 200:
                        break
            except Exception:
                time.sleep(3)
        else:
            raise SystemExit("not healthy")
        payload = json.loads(Path(args.payload).read_text(encoding="utf-8-sig"))
        payload.setdefault("stream", True)
        if "model" not in payload:
            payload["model"] = cfg["models"][args.model_id].get("useModelName")
        res = sse_run(base, payload, out / "run")
        (out / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({k: res.get(k) for k in ("done", "finish_reason", "first_delta_s", "total_s")}), flush=True)
        if res.get("timings"):
            print(json.dumps(res["timings"]), flush=True)
    finally:
        time.sleep(1)
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        log.close()


if __name__ == "__main__":
    main()
