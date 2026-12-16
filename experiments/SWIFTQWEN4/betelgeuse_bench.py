#!/usr/bin/env python3
"""Start one Betelgeuse bel-server profile, run matched probe requests, record evidence.

Usage:
  python betelgeuse_bench.py --exe D:/AI/projects/betelgeuse/build-sm89/bin/bel-server.exe \
      --profile profiles/betelgeuse/legacy-ud.json --port 18110 --out D:/AI/evidence/.../run-1 \
      --steps steps-agent.json

Profile JSON: {"args": [...], "env": {...}, "model_name": "qwen4-35b-a3b"}
"""
import argparse
import ctypes
import ctypes.wintypes as wt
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

try:
    import psutil  # noqa: E402
except Exception:
    psutil = None


class PROCESS_MEMORY_COUNTERS_EX(ctypes.Structure):
    _fields_ = [
        ("cb", wt.DWORD),
        ("PageFaultCount", wt.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
        ("PrivateUsage", ctypes.c_size_t),
    ]


def process_rss_mib(pid):
    if psutil is not None:
        try:
            p = psutil.Process(pid)
            # include children
            rss = p.memory_info().rss
            for ch in p.children(recursive=True):
                try:
                    rss += ch.memory_info().rss
                except Exception:
                    pass
            return int(rss / 1048576)
        except Exception:
            return None
    try:
        k32 = ctypes.windll.kernel32
        psapi = ctypes.windll.psapi
        h = k32.OpenProcess(0x0400 | 0x0010, False, pid)  # QUERY_INFORMATION | VM_READ
        if not h:
            return None
        try:
            c = PROCESS_MEMORY_COUNTERS_EX()
            c.cb = ctypes.sizeof(c)
            if psapi.GetProcessMemoryInfo(h, ctypes.byref(c), c.cb):
                return int(c.PeakWorkingSetSize / 1048576)
        finally:
            k32.CloseHandle(h)
    except Exception:
        pass
    return None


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


def http_json(url, timeout=5):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True)
    ap.add_argument("--profile", required=True, type=Path)
    ap.add_argument("--port", type=int, default=18110)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--steps", required=True, type=Path)
    ap.add_argument("--load-timeout", type=int, default=1200)
    args = ap.parse_args()

    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    profile = json.loads(args.profile.read_text(encoding="utf-8-sig"))
    steps = json.loads(args.steps.read_text(encoding="utf-8-sig"))

    exe = Path(args.exe)
    cmd = [str(exe)] + [str(a) for a in profile.get("args", [])] + [
        "--host", "127.0.0.1", "--port", str(args.port)]
    env = dict(os.environ)
    env.setdefault("CUDA_DEVICE_ORDER", "PCI_BUS_ID")
    env.setdefault("CUDA_VISIBLE_DEVICES", "0")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    # build bin + CUDA 12.8 runtime must be discoverable
    cuda_bin = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin"
    env["PATH"] = str(exe.parent) + os.pathsep + cuda_bin + os.pathsep + env.get("PATH", "")
    env.update({str(k): str(v) for k, v in (profile.get("env") or {}).items()})
    meta = {
        "command": cmd,
        "profile": profile,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    (out / "manifest.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    log = open(out / "server.log", "wb")
    proc = subprocess.Popen(cmd, cwd=str(exe.parent), env=env, stdout=log, stderr=subprocess.STDOUT)
    samples = []
    stop = threading.Event()

    def sampler():
        while not stop.is_set():
            s = gpu_sample()
            if s:
                s = dict(s)
                s["t"] = round(time.time(), 1)
                rss = process_rss_mib(proc.pid)
                if rss is not None:
                    s["proc_rss_mib"] = rss
                samples.append(s)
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
                payload["model"] = profile.get("model_name", "qwen4-35b-a3b")
            if step.get("reasoning_effort"):
                payload["reasoning_effort"] = step["reasoning_effort"]
            if step.get("max_tokens"):
                payload["max_tokens"] = step["max_tokens"]
            for r in range(step.get("repeats", 1)):
                run_dir = out / f"{i + 1:02d}-{step['id']}" / f"r{r + 1}"
                t = time.time()
                res = sse_run(base, payload, run_dir)
                res.update({"step": step["id"], "repeat": r + 1, "wall_s": round(time.time() - t, 1),
                            "prompt_chars": sum(len(str(m.get("content", ""))) for m in payload.get("messages", []))})
                results.append(res)
                print(json.dumps({k: res.get(k) for k in ("step", "repeat", "done", "finish_reason",
                                                          "first_delta_s", "total_s", "error")}, ensure_ascii=True), flush=True)
        summary = {
            "steps": results,
            "gpu_peak_mib": max((s["used_mib"] for s in samples), default=None),
            "ram_peak_mib": max((s.get("proc_rss_mib", 0) for s in samples), default=None),
            "gpu_samples": len(samples),
        }
        (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"gpu_peak_mib": summary["gpu_peak_mib"],
                          "ram_peak_mib": summary["ram_peak_mib"], "runs": len(results)}))
    finally:
        stop.set()
        time.sleep(1)
        if proc.poll() is None:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        log.close()
        (out / "gpu_samples.json").write_text(json.dumps(samples), encoding="utf-8")


if __name__ == "__main__":
    main()
