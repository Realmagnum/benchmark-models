#!/usr/bin/env python3
"""Start llama-server for Mistral 5 Nano (NemoChonk) and run JSON steps with evidence.

Usage:
  python llama_bench.py --server D:/AI/projects/llamacpp-nemochonk/build-cu128-ninja/bin/llama-server.exe \
    --model F:/_AI/models/Mistral-NanoChonk-95B-A7B-GSQ-RCO/Mistral-NanoChonk-95B-A7B-GSQ-RCO-mix-d200.gguf \
    --out D:/AI/evidence/benchmark-models/MISTRAL5NANO/<run-id> --port 18130 --ctx 8192 \
    --n-cpu-moe 30 --reasoning-effort low --steps steps-smoke.json --repeats 1
"""
import argparse, json, os, re, subprocess, sys, threading, time, urllib.request, urllib.error
from pathlib import Path

def http_json(url, timeout=10, data=None):
    req = urllib.request.Request(url, data=None if data is None else json.dumps(data).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())

def gpu_sample():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total,utilization.gpu,temperature.gpu",
                              "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
        v = [x.strip() for x in out.stdout.strip().split(",")]
        return {"used_mib": int(v[0]), "total_mib": int(v[1]), "util": int(v[2]), "temp_c": int(v[3])}
    except Exception:
        return None

_psutil = None
try:
    import psutil as _psutil  # type: ignore
except Exception:
    _psutil = None

def proc_mem(pid):
    try:
        if _psutil is not None:
            p = _psutil.Process(pid)
            return {"rss_mib": int(p.memory_info().rss / 1048576), "private_mib": int(getattr(p.memory_info(), 'private', 0) / 1048576)}
    except Exception:
        pass
    return {}

def stream_request(port, payload, timeout=1800):
    t0 = time.time()
    body = dict(payload)
    body["stream"] = True
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    chunks = []
    first_delta = None
    text = []
    reasoning = []
    finish = None
    usage = None
    timings = None
    done = False
    with urllib.request.urlopen(req, timeout=timeout) as r:
        for raw in r:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                done = True
                break
            try:
                obj = json.loads(data)
            except Exception:
                continue
            chunks.append(obj)
            if first_delta is None and obj.get("choices"):
                first_delta = time.time() - t0
            for ch in obj.get("choices", []) or []:
                d = ch.get("delta") or {}
                if d.get("content"):
                    text.append(d["content"])
                if d.get("reasoning") or d.get("reasoning_content"):
                    reasoning.append(d.get("reasoning") or d.get("reasoning_content"))
                if ch.get("finish_reason"):
                    finish = ch["finish_reason"]
            if obj.get("usage"):
                usage = obj["usage"]
            if obj.get("timings"):
                timings = obj["timings"]
    return {"wall_s": round(time.time() - t0, 3), "first_delta_s": None if first_delta is None else round(first_delta, 3),
            "done_marker": done, "chunks": len(chunks), "finish_reason": finish, "usage": usage, "timings": timings,
            "content": "".join(text), "reasoning": "".join(reasoning)}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--port", type=int, default=18130)
    ap.add_argument("--ctx", type=int, default=8192)
    ap.add_argument("--n-cpu-moe", type=int, default=30)
    ap.add_argument("--reasoning-effort", default="low")
    ap.add_argument("--reasoning", default="on")
    ap.add_argument("--steps", required=True)
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--load-timeout", type=int, default=1800)
    ap.add_argument("--load-mode", default=None, choices=[None, "auto", "mmap", "mlock", "mmap+mlock", "none"])
    ap.add_argument("--extra", nargs="*", default=[])
    ap.add_argument("--extra-arg", action="append", default=[])
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    steps = json.loads(Path(args.steps).read_text(encoding="utf-8-sig"))
    cmd = [args.server, "-m", args.model, "--host", "127.0.0.1", "--port", str(args.port), "--alias", "nemochonk",
           "-c", str(args.ctx), "-np", "1", "-ngl", "99", "--n-cpu-moe", str(args.n_cpu_moe), "-fa", "on", "--jinja",
           "--reasoning-effort", args.reasoning_effort] + (["--reasoning", args.reasoning] if args.reasoning else []) + (["--load-mode", args.load_mode] if args.load_mode else []) + list(args.extra) + list(args.extra_arg)
    env = dict(os.environ)
    env.setdefault("CUDA_DEVICE_ORDER", "PCI_BUS_ID")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    meta = {"command": cmd, "cwd": os.getcwd(), "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "env_subset": {k: env.get(k) for k in ("CUDA_DEVICE_ORDER", "GGML_CUDA_MMQ_PREC", "CUDA_PATH")},
            "steps_file": str(args.steps)}
    (out / "manifest.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    logf = open(out / "server.log", "wb")
    t_start = time.time()
    proc = subprocess.Popen(cmd, stdout=logf, stderr=subprocess.STDOUT, env=env, cwd=str(out))
    (out / "pid.txt").write_text(str(proc.pid), encoding="utf-8")
    samples = []
    stop = threading.Event()
    def sampler():
        while not stop.is_set():
            s = gpu_sample()
            if s:
                s["t"] = round(time.time() - t_start, 1)
                s.update(proc_mem(proc.pid))
                samples.append(s)
            stop.wait(3.0)
    th = threading.Thread(target=sampler, daemon=True)
    th.start()

    healthy = False
    load_s = None
    try:
        deadline = time.time() + args.load_timeout
        while time.time() < deadline:
            if proc.poll() is not None:
                break
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{args.port}/health", timeout=3) as r:
                    if r.status == 200:
                        healthy = True
                        load_s = round(time.time() - t_start, 2)
                        break
            except Exception:
                pass
            time.sleep(2)
        results = []
        if healthy:
            for st in steps:
                for rep in range(args.repeats):
                    if st.get("prompt_repeat"):
                        pr = st["prompt_repeat"]
                        st = dict(st, prompt=pr.get("prefix", "") + "\n" + (pr["text"] + "\n") * int(pr["count"]) + pr.get("suffix", ""))
                    if st.get("prompt_build"):
                        pb = st["prompt_build"]
                        filler = (pb["filler"] + "\n") * int(pb["count"])
                        for nd in sorted(pb.get("needles", []), key=lambda x: x["at"]):
                            pos = int(len(filler) * float(nd["at"]))
                            pos = filler.find("\n", pos)
                            if pos < 0:
                                pos = len(filler)
                            filler = filler[:pos] + "\n" + nd["text"] + "\n" + filler[pos:]
                        st = dict(st, prompt=pb.get("prefix", "") + "\n" + filler + "\n" + pb.get("suffix", ""))
                    base = st.get("payload") or {"messages": [{"role": "user", "content": st["prompt"]}]}
                    payload = dict(base)
                    payload.setdefault("model", "nemochonk")
                    payload.setdefault("temperature", 0)
                    payload.setdefault("top_p", 1)
                    if "max_tokens" in st:
                        payload.setdefault("max_tokens", st["max_tokens"])
                    if st.get("reasoning_effort"):
                        payload.setdefault("reasoning_effort", st["reasoning_effort"])
                    mode = st.get("mode", "chat")
                    t0 = time.time()
                    if mode == "stream":
                        res = stream_request(args.port, payload)
                        results.append({"id": st["id"], "rep": rep, "mode": "stream", **res})
                    else:
                        payload["stream"] = False
                        res = json.loads(json.dumps(payload))
                        req = urllib.request.Request(f"http://127.0.0.1:{args.port}/v1/chat/completions", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
                        with urllib.request.urlopen(req, timeout=1800) as r:
                            resp = json.loads(r.read().decode())
                        choices = resp.get("choices") or [{}]
                        msg = choices[0].get("message") or {}
                        results.append({"id": st["id"], "rep": rep, "mode": "chat", "wall_s": round(time.time() - t0, 3),
                                        "finish_reason": choices[0].get("finish_reason"), "usage": resp.get("usage"),
                                        "timings": resp.get("timings"), "content": msg.get("content", ""),
                                        "reasoning": msg.get("reasoning_content") or msg.get("reasoning") or "",
                                        "tool_calls": msg.get("tool_calls")})
                    (out / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            results = []
        summary = {"healthy": healthy, "load_s": load_s, "rc": proc.poll(), "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                   "results": len(results), "vram_peak_mib": max([s.get("used_mib", 0) for s in samples] or [0]),
                   "rss_peak_mib": max([s.get("rss_mib", 0) for s in samples] or [0])}
        (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        (out / "telemetry.jsonl").write_text("\n".join(json.dumps(s) for s in samples), encoding="utf-8")
        print(json.dumps(summary, ensure_ascii=False))
    finally:
        stop.set()
        try:
            proc.terminate()
            try:
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                proc.kill()
        except Exception:
            pass
        logf.close()

if __name__ == "__main__":
    main()
