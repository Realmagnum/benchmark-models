#!/usr/bin/env python3
"""One matched INKLING2 run: config -> maya server -> bench client -> shutdown.

Only the PID created by this script is ever terminated. All logs/configs are
written under D:\\AI\\evidence\\benchmark-models\\INKLING2\\<run-id>.
"""
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ENGINE_ROOT = Path(r"D:\AI\runtimes\maya-inkling-mini")
MODEL_DIR = Path(r"D:\AI\models\hf\alesha-pro\Inkling-2-Mini-GSQ-RCO-Uncensored-GGUF")
EVIDENCE = Path(r"D:\AI\evidence\benchmark-models\INKLING2")
BENCH = Path(__file__).with_name("bench_ik2.py")


def port_free(port):
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def http_ok(url, timeout=5):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status
    except Exception:
        return None


def vram_mib():
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=15,
        ).stdout.strip().splitlines()[0]
        return int(out)
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--ctx", type=int, default=32768)
    ap.add_argument("--draft", choices=["on", "off"], default="off")
    ap.add_argument("--ablate", choices=["on", "off"], default="off")
    ap.add_argument("--env", default="{}", help="JSON env overrides for the engine")
    ap.add_argument("--extra-args", default="[]", help="JSON list of extra engine args")
    ap.add_argument("--kv-streaming", choices=["auto", "on", "off"], default=None)
    ap.add_argument("--kv-resident", type=int, default=None, help="full-attention visits kept in VRAM")
    ap.add_argument("--draft-ctx", type=int, default=None, help="IK2_DRAFT_CTX cap for the drafter's KV")
    ap.add_argument("--draft-gate", choices=["on", "off"], default=None,
                    help="off disables the runtime speculation gate (IK2_DRAFT_GATE=0)")
    ap.add_argument("--draft-adapt", choices=["on", "off"], default=None,
                    help="off fixes the draft width at maximum (IK2_DRAFT_ADAPT=0)")
    ap.add_argument("--port", type=int, default=18120)
    ap.add_argument("--engine-root", default=str(ENGINE_ROOT),
                    help="engine tree to build the command from (a fork's, for patched-engine runs)")
    ap.add_argument("--mode", choices=["smoke", "short", "ladder"], default="ladder")
    ap.add_argument("--sizes", default="256,1024,4096,16384,32768,65536,98304,131072,196608,262144")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--max-tokens", type=int, default=64)
    ap.add_argument("--startup-timeout", type=int, default=1800)
    a = ap.parse_args()

    run_dir = EVIDENCE / a.run_id
    if run_dir.exists():
        raise SystemExit(f"run dir already exists: {run_dir}")
    run_dir.mkdir(parents=True)
    if not port_free(a.port):
        raise SystemExit(f"port {a.port} is not free")
    model = MODEL_DIR / "Inkling-2-Mini-GSQ-RCO-IQ3_S.gguf"
    draft = MODEL_DIR / "dspark-Inkling-2-Mini-Q8_0.gguf"
    direction = MODEL_DIR / "refusal-directions" / "Inkling-2-Mini-GSQ-RCO-IQ3_S-refusal-direction.gguf"
    engine_root = Path(a.engine_root)
    exe = engine_root / "build" / "maya-ik2.exe"
    if not exe.is_file():
        raise SystemExit(f"engine not built: {exe}")
    for p in (model, draft, direction):
        if not p.is_file():
            raise SystemExit(f"missing input: {p}")

    args = ["--model", str(model), "--max-context", str(a.ctx),
            "--drafting", a.draft, "--chunk", "512"]
    if a.draft == "on":
        args += ["--draft", str(draft)]
    if a.ablate == "on":
        args += ["--ablate", str(direction), "--ablate-default", "on"]
    if a.kv_streaming:
        args += ["--kv-streaming", a.kv_streaming]
    if a.kv_resident is not None:
        args += ["--kv-resident", str(a.kv_resident)]
    args += json.loads(a.extra_args)
    env = {"IK2_KV": "fp8"}
    if a.draft_ctx is not None:
        env["IK2_DRAFT_CTX"] = str(a.draft_ctx)
    if a.draft_gate == "off":
        env["IK2_DRAFT_GATE"] = "0"
    if a.draft_adapt == "off":
        env["IK2_DRAFT_ADAPT"] = "0"
    env.update(json.loads(a.env))
    cfg = {
        "exe": str(exe),
        "args": args,
        "env": env,
        "tokenizer": str(MODEL_DIR / "tokenizer"),
        "model_name": "inkling-2-mini",
        "log": str(run_dir / "engine.log"),  # captures the engine's own startup plan
    }
    cfg_path = run_dir / "config.json"
    cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    base = f"http://127.0.0.1:{a.port}"
    manifest = {
        "experiment": "INKLING2", "run_id": a.run_id,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "host": "srv-test", "config": cfg, "config_path": str(cfg_path),
        "port": a.port, "mode": a.mode, "sizes": a.sizes,
        "repeats": a.repeats, "max_tokens": a.max_tokens,
        "vram_idle_mib": vram_mib(), "server_pid": None, "startup_s": None,
        "health_status": None, "server_exit": None, "errors": [],
    }
    out_log = (run_dir / "server.stdout.log").open("w", encoding="utf-8")
    err_log = (run_dir / "server.stderr.log").open("w", encoding="utf-8")
    cmd = [sys.executable, "-m", "serve.server", "--engine", "maya",
           "--config", str(cfg_path), "--host", "127.0.0.1", "--port", str(a.port)]
    manifest["server_cmd"] = " ".join(cmd)
    t0 = time.time()
    proc = subprocess.Popen(cmd, cwd=str(engine_root), stdout=out_log, stderr=err_log)
    manifest["server_pid"] = proc.pid
    print(f"[{a.run_id}] server pid={proc.pid}, waiting for /health", flush=True)
    status = None
    while time.time() - t0 < a.startup_timeout:
        status = http_ok(base + "/health", timeout=5)
        if status == 200:
            break
        if proc.poll() is not None:
            manifest["errors"].append(f"server exited early with {proc.returncode}")
            break
        time.sleep(5)
    manifest["startup_s"] = round(time.time() - t0, 1)
    manifest["health_status"] = status
    manifest["vram_after_load_mib"] = vram_mib()

    if status == 200:
        bench_out = run_dir / "bench"
        bench_cmd = [sys.executable, str(BENCH), "--base", base, "--model", "inkling-2-mini",
                     "--out", str(bench_out), "--mode", a.mode, "--sizes", a.sizes,
                     "--repeats", str(a.repeats), "--max-tokens", str(a.max_tokens)]
        with (run_dir / "bench.log").open("w", encoding="utf-8") as blog:
            cp = subprocess.run(bench_cmd, stdout=blog, stderr=subprocess.STDOUT)
        manifest["bench_exit"] = cp.returncode
        if cp.returncode:
            manifest["errors"].append(f"bench exit {cp.returncode}")
        (run_dir / "summary.json").write_text(json.dumps({"run": str(run_dir)}, indent=2), encoding="utf-8")
    else:
        manifest["errors"].append("server never became healthy")

    # Shut down only the process tree created above.
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                           capture_output=True, text=True)
            proc.wait(timeout=30)
    manifest["server_exit"] = proc.returncode
    manifest["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    out_log.close()
    err_log.close()
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[{a.run_id}] done health={status} exit={proc.returncode}", flush=True)


if __name__ == "__main__":
    main()
