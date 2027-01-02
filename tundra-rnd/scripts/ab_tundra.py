#!/usr/bin/env python3
"""Clean A-B-B-A benchmark runner for Tundra/Strata branches.

Methodology features:
- Clean environment isolation (strips stray STRATA_*/GGML_* vars, isolates STRATA_DRAFT_COSTS_DIR).
- Pre/post GPU idle checks + continuous nvidia-smi telemetry (clocks, temp, power, VRAM, util).
- Optional GPU clock locking (--lock-clocks <MHz> or spec["lock_gpu_clocks_mhz"]).
- Robust statistics: median, MAD (Median Absolute Deviation), robust CV (%), and significance verdict
  requiring |delta| >= min_effect_pct (default 2.0%) AND |delta| >= mad_multiplier * noise_floor_pct (default 2.0x).
"""
import argparse
import hashlib
import json
import os
import socket
import statistics
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

from canary_quality import needle_payload
from gates import check_path, quality

EXP_DIR = Path(__file__).resolve().parents[2] / 'experiments' / 'SWIFTQWEN4'
CONTROL_DIR = Path(r"D:\!Projects\Tundra\terminal")
sys.path.insert(0, str(EXP_DIR.parent / "QWEN4IQ4"))
try:
    from sse_capture import run as sse_run  # noqa: E402
except ImportError:
    sse_run = None

KEEP_ENV_PREFIXES = (
    "SYSTEMROOT", "COMSPEC", "PATHEXT", "WINDIR", "PATH", "TEMP", "TMP",
    "USERPROFILE", "LOCALAPPDATA", "APPDATA", "PROGRAMDATA", "PROGRAMFILES",
    "CUDA_PATH", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE",
    "HOMEDRIVE", "HOMEPATH", "OS",
)


def make_clean_env(arm_env: dict, draft_dir: Path) -> dict:
    env = {}
    for k, v in os.environ.items():
        ku = k.upper()
        if any(ku == p or ku.startswith(p + "_") for p in KEEP_ENV_PREFIXES):
            env[k] = v
    env["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"
    env["STRATA_NO_ARENA_THP"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["STRATA_DRAFT_COSTS_DIR"] = str(draft_dir)
    env['TEMP'] = env['TMP'] = str(draft_dir.parent)
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    for k, v in (arm_env or {}).items():
        if v is None:
            env.pop(k, None)
        else:
            env[k] = str(v)
    return env


def _parse_float(raw: str):
    try:
        return float(raw.strip())
    except Exception:
        return None


def _parse_int(raw: str):
    try:
        return int(float(raw.strip()))
    except Exception:
        return None


def gpu_sample():
    try:
        r = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=memory.used,memory.total,utilization.gpu,temperature.gpu,clocks.gr,clocks.mem,power.draw",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True, text=True, timeout=10,
        )
        v = [x.strip() for x in r.stdout.strip().splitlines()[0].split(",")]
        return {
            "used_mib": _parse_int(v[0]),
            "total_mib": _parse_int(v[1]),
            "util": _parse_int(v[2]),
            "temp_c": _parse_int(v[3]),
            "clock_gr_mhz": _parse_int(v[4]) if len(v) > 4 else None,
            "clock_mem_mhz": _parse_int(v[5]) if len(v) > 5 else None,
            "power_w": _parse_float(v[6]) if len(v) > 6 else None,
        }
    except Exception:
        return None


def summarize_gpu_samples(samples: list) -> dict:
    if not samples:
        return {}
    def _vals(key):
        return [s[key] for s in samples if s.get(key) is not None]
    gr = _vals("clock_gr_mhz")
    mem = _vals("clock_mem_mhz")
    temps = _vals("temp_c")
    pwr = _vals("power_w")
    used = _vals("used_mib")
    return {
        "samples_n": len(samples),
        "peak_mib": max(used) if used else None,
        "clock_gr_med_mhz": round(statistics.median(gr), 1) if gr else None,
        "clock_gr_min_mhz": min(gr) if gr else None,
        "clock_gr_max_mhz": max(gr) if gr else None,
        "clock_mem_med_mhz": round(statistics.median(mem), 1) if mem else None,
        "temp_med_c": round(statistics.median(temps), 1) if temps else None,
        "temp_max_c": max(temps) if temps else None,
        "power_med_w": round(statistics.median(pwr), 1) if pwr else None,
        "power_max_w": round(max(pwr), 1) if pwr else None,
    }


def lock_gpu_clocks(mhz: int) -> bool:
    if not mhz or mhz <= 0:
        return False
    r = subprocess.run(
        ["nvidia-smi", "-lgc", f"{mhz},{mhz}"],
        capture_output=True, text=True, timeout=15,
    )
    if r.returncode != 0:
        print(
            f"WARN: failed to lock GPU clocks to {mhz} MHz (needs elevated privileges): "
            f"{(r.stderr or r.stdout).strip()}",
            file=sys.stderr, flush=True,
        )
        return False
    print(f"INFO: locked GPU graphics clock to {mhz} MHz", flush=True)
    return True


def reset_gpu_clocks() -> None:
    subprocess.run(["nvidia-smi", "-rgc"], capture_output=True, text=True, timeout=15)


def gpu_idle_check(max_used_mib: int = 2500, timeout_s: int = 45) -> dict:
    deadline = time.time() + timeout_s
    last = None
    while time.time() < deadline:
        r = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.used,memory.total,driver_version,clocks.gr,temperature.gpu,power.draw,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True, text=True, timeout=10,
        )
        apps = subprocess.run(
            ["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=10,
        )
        r.check_returncode()
        apps.check_returncode()
        parts = [x.strip() for x in r.stdout.strip().splitlines()[0].split(",")]
        used = int(parts[1])
        comp = [
            ln.strip() for ln in apps.stdout.strip().splitlines()
            if ln.strip() and ("n/a" not in ln.split(",")[-1].lower()
                                or any(x in ln.lower() for x in ("strata.exe", "tundra.exe", "llama-server.exe", "llama-cli.exe")))
        ]
        last = {
            "gpu": parts[0],
            "used_mib": used,
            "total_mib": int(parts[2]),
            "driver": parts[3],
            "clock_gr_mhz": _parse_int(parts[4]) if len(parts) > 4 else None,
            "temp_c": _parse_int(parts[5]) if len(parts) > 5 else None,
            "power_w": _parse_float(parts[6]) if len(parts) > 6 else None,
            "compute_apps": comp,
            'util': int(parts[7]),
        }
        if used <= max_used_mib and last['util'] <= 10 and not comp:
            return last
        time.sleep(1.5)
    raise RuntimeError(f"GPU not idle before/after run: {last}")


def robust_stats(vals: list) -> dict:
    """Compute median, MAD, and robust CV (%) for a numeric sequence."""
    if not vals:
        return {"vals": [], "med": None, "mad": None, "mad_pct": None, "cv_pct": None}
    med = statistics.median(vals)
    abs_devs = [abs(x - med) for x in vals]
    mad = statistics.median(abs_devs)
    mad_pct = (mad / med * 100.0) if med else None
    # 1.4826 * MAD is the consistent estimator of sigma for a normal distribution
    cv_pct = (1.4826 * mad / med * 100.0) if med else None
    return {
        "vals": [round(x, 2) for x in vals],
        "med": med,
        "mad": round(mad, 3),
        "mad_pct": mad_pct,
        "cv_pct": round(cv_pct, 2) if cv_pct is not None else None,
    }


def classify_delta(delta_pct, mad_a_pct, mad_b_pct, min_effect_pct: float, mad_multiplier: float) -> dict:
    if delta_pct is None:
        return {"delta_pct": None, "noise_floor_pct": None, "verdict": "missing"}
    noise_floor = max(mad_a_pct or 0.0, mad_b_pct or 0.0) * mad_multiplier
    threshold = max(min_effect_pct, noise_floor)
    if delta_pct >= threshold:
        verdict = "pass_gain"
    elif delta_pct <= -threshold:
        verdict = "regression"
    else:
        verdict = "neutral_or_noise"
    return {
        "delta_pct": round(delta_pct, 2),
        "noise_floor_pct": round(noise_floor, 2),
        "threshold_pct": round(threshold, 2),
        "verdict": verdict,
    }


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_inputs(spec, exe):
    for name, (size, mtime, digest) in spec.get('model_inputs', {}).items():
        path = Path(name)
        stamp = path.stat()
        if ((size, mtime) != (stamp.st_size, stamp.st_mtime_ns)
                or (digest and sha256_file(path) != digest)):
            raise ValueError(f'INVALID_INPUT: model changed mid-run: {name}')
    if 'runtime_dlls' in spec:
        actual = {f.name: sha256_file(f) for f in exe.parent.glob('*.dll')}
        if actual != spec['runtime_dlls']:
            raise ValueError('INVALID_INPUT: runtime DLLs changed mid-run')


def apply_arg_overrides(args: list, overrides: dict) -> list:
    out = list(args)
    repl = (overrides or {}).get("args_replace") or {}
    i = 0
    while i < len(out):
        if out[i] in repl and i + 1 < len(out):
            if repl[out[i]] is None:
                del out[i:i+2]
                continue
            out[i + 1] = str(repl[out[i]])
            i += 2
        else:
            i += 1
    for flag in (overrides or {}).get("args_remove") or []:
        while flag in out:
            idx = out.index(flag)
            del out[idx:idx+2 if idx + 1 < len(out) and not str(out[idx+1]).startswith("--") else idx+1]
    for a in (overrides or {}).get("args_append") or []:
        out.append(str(a))
    return out


def extract_engine_highlights(log_path: Path) -> dict:
    if not log_path.exists():
        return {}
    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    keep = []
    keys = (
        "STRATA_", "CUDA_MODULE_LOADING", "ADAPT_FETCH", "MMVQ", "AD102", "expert cache",
        "resident RAM", "filling the GPU", "prefill", "warm_gemm", "window warm-up",
        "lookup-max-t", "KV streaming", "prompt ", "rtx30", "RTX30", "draft head", "suffix drafts"
    )
    for ln in lines:
        if any(k in ln for k in keys):
            keep.append(ln)
    return {"line_count": len(lines), "highlights": keep[:100]}


def run_one_arm(run_tag: str, arm_key: str, arm: dict, base_profile: dict, prof_ov: dict,
                steps: list, run_dir: Path, port: int, load_timeout: int, exe_sha: str, control=CONTROL_DIR) -> dict:
    if sse_run is None:
        raise RuntimeError(f"sse_capture module not found in {EXP_DIR.parent / 'QWEN4IQ4'}")

    pre_gpu = gpu_idle_check()
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', port))
    run_dir.mkdir(parents=True, exist_ok=False)
    bench_out = run_dir / "bench"
    bench_out.mkdir(parents=True, exist_ok=False)

    prof = dict(base_profile)
    prof["exe"] = str(Path(arm["exe"]))
    prof["lib_dirs"] = [str(Path(arm["exe"]).parent)]
    prof["cwd"] = str(run_dir)
    prof["host"] = "127.0.0.1"
    prof["port"] = port
    prof["log"] = str(bench_out / "engine.log")
    prof["open_browser"] = False
    prof["args"] = apply_arg_overrides(apply_arg_overrides(base_profile["args"], prof_ov), arm.get('profile_overrides'))
    prof["env"] = {k: str(v) for k, v in arm.get('env', {}).items() if v is not None}
    prof['env']['STRATA_MANIFEST'] = str(bench_out / 'engine-manifest.json')
    cfg_path = bench_out / "profile.json"
    cfg_path.write_text(json.dumps(prof, ensure_ascii=False, indent=2), encoding="utf-8")

    draft_dir = run_dir / "draft-costs"
    draft_dir.mkdir()
    clean_env = make_clean_env(prof['env'], draft_dir)

    cmd = [
        sys.executable, "-u", str(control / "serve" / "server.py"),
        "--engine", "strata", "--config", str(cfg_path),
        "--host", "127.0.0.1", "--port", str(port), "--no-api-key",
    ]
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    log_fh = open(bench_out / "server.log", "wb")
    proc = subprocess.Popen(cmd, cwd=str(control), env=clean_env, stdout=log_fh, stderr=subprocess.STDOUT, creationflags=flags)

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

    base_url = f"http://127.0.0.1:{port}"
    t0 = time.time()
    cold_load_s = None
    step_rows = []
    try:
        health = None
        while time.time() - t0 < load_timeout:
            if proc.poll() is not None:
                raise RuntimeError(f"{run_tag}: server exited early rc={proc.returncode}; see {bench_out / 'server.log'}")
            try:
                with urllib.request.urlopen(base_url + "/health", timeout=5) as r:
                    health = json.loads(r.read())
                break
            except Exception:
                time.sleep(2)
        if health is None:
            raise RuntimeError(f"{run_tag}: server health timeout after {load_timeout}s")
        cold_load_s = round(time.time() - t0, 2)
        startup = check_path(bench_out, arm.get('startup', {}))
        warmups = []

        for i, step in enumerate(steps):
            if 'needles' in step:
                payload = needle_payload(base_url, prof['model_name'], step['needles'], 120)
            elif 'request' in step:
                payload = dict(step['request'])
            else:
                pfile = EXP_DIR / step['payload']
                payload = json.loads(pfile.read_text(encoding='utf-8-sig'))
            payload.setdefault("stream", True)
            payload.setdefault("model", prof.get("model_name"))
            if step.get("reasoning_effort"):
                payload["reasoning_effort"] = step["reasoning_effort"]
            if step.get("max_tokens"):
                payload["max_tokens"] = step["max_tokens"]
            for r in range(step.get("repeats", 1)):
                step_dir = bench_out / f"{i+1:02d}-{step['id']}" / f"r{r+1}"
                res = sse_run(base_url, payload, step_dir)
                if res.get("error") or not res.get("done"):
                    raise RuntimeError(f"{run_tag} step {step['id']} failed: {res.get('error')}")
                ans = res.get("answer") or ""
                gate = quality(res, step)
                if step.get('warmup') and not gate['passed']:
                    raise ValueError(f"INVALID_SMOKE: {step['id']} {gate}")
                if step.get('warmup'):
                    warmups.append({'step': step['id'], 'total_s': res['total_s'], 'quality': gate,
                                    'finish_reason': res['finish_reason'], 'answer_sha256': hashlib.sha256(ans.encode()).hexdigest()})
                    continue
                t = res.get("timings") or {}
                u = res.get("usage") or {}
                rtok = (u.get("completion_tokens_details") or {}).get("reasoning_tokens")
                step_rows.append({
                    "step": step["id"],
                    "quality": gate,
                    "payload_sha256": hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest(),
                    "cached_tokens": (u.get('prompt_tokens_details') or {}).get('cached_tokens'),
                    "repeat": r + 1,
                    "prompt_tokens": u.get("prompt_tokens"),
                    "completion_tokens": u.get("completion_tokens"),
                    "reasoning_tokens": rtok,
                    "prompt_per_s": t.get("prompt_per_second"),
                    "decode_per_s": t.get("predicted_per_second"),
                    "draft_accepted": t.get("draft_n_accepted"),
                    "draft_total": t.get("draft_n"),
                    "first_delta_s": res.get("first_delta_s"),
                    "total_s": res.get("total_s"),
                    "finish_reason": res.get("finish_reason"),
                    "answer_sha16": hashlib.sha256(ans.encode("utf-8")).hexdigest()[:16],
                    "answer_len": len(ans),
                    "tool_calls_sha16": hashlib.sha256(json.dumps(res.get("tool_calls") or [], sort_keys=True).encode("utf-8")).hexdigest()[:16],
                })
        active = check_path(bench_out, arm.get('active', {}))
    finally:
        stop.set()
        th.join(timeout=5)
        if proc.poll() is None and os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        elif proc.poll() is None:
            proc.terminate()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        log_fh.close()
        (bench_out / 'process.json').write_text(json.dumps(dict(pid=proc.pid, cmd=cmd, start=t0,
            end=time.time(), rc=proc.returncode)), encoding='utf-8')

    post_gpu = gpu_idle_check(timeout_s=45)
    telemetry = summarize_gpu_samples(samples)
    return {
        "run_tag": run_tag,
        "startup": startup, "active": active, 'warmups': warmups,
        "arm": arm_key,
        "label": arm.get("label", arm_key),
        "exe_sha256": exe_sha,
        "env_overrides": arm.get("env") or {},
        "cold_load_s": cold_load_s,
        "gpu_peak_mib": telemetry.get("peak_mib"),
        "gpu_telemetry": telemetry,
        "wall_s": round(time.time() - t0, 2),
        "pre_gpu": pre_gpu,
        "post_gpu": post_gpu,
        "steps": step_rows,
        "engine_highlights": extract_engine_highlights(bench_out / "engine.log"),
    }


def store(path, data):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)


def main():
    ap = argparse.ArgumentParser(description="Clean A-B-B-A benchmark runner for Tundra/Strata")
    ap.add_argument("--spec", required=True, help="Path to JSON benchmark spec")
    ap.add_argument("--lock-clocks", type=int, default=0, help="Lock GPU graphics clock (MHz) via nvidia-smi -lgc")
    ap.add_argument("--min-effect-pct", type=float, default=None, help="Minimum gain/regression threshold in percent (default: 2.0)")
    ap.add_argument("--mad-multiplier", type=float, default=None, help="Noise floor multiplier on MAD%% (default: 2.0)")
    args = ap.parse_args()

    spec = json.loads(Path(args.spec).read_text(encoding="utf-8-sig"))
    out_dir = Path(spec["out_dir"]).resolve()
    if out_dir.is_relative_to(EXP_DIR.parents[1]):
        ap.error('Use an evidence directory outside Git')
    control = Path(spec.get('terminal', CONTROL_DIR)).resolve()
    base_profile = json.loads(Path(spec["base_profile"]).read_text(encoding="utf-8-sig"))
    prof_ov = spec.get("profile_overrides") or {}
    steps = json.loads(Path(spec["steps"]).read_text(encoding="utf-8-sig")) if isinstance(spec["steps"], str) else spec["steps"]
    arms = spec["arms"]
    seq = spec.get("sequence", ["A", "B", "B", "A"])
    if not seq or any(k not in arms for k in seq) or not any(not s.get('warmup') for s in steps):
        ap.error('Missing arm or workload')
    if len(set(s['id'] for s in steps)) != len(steps):
        ap.error('Duplicate step IDs')
    for arm in arms.values():
        if str(arm.get('env', {}).get('STRATA_ADAPT_FETCH')) == '2':
            rules = arm.setdefault('startup', {})
            rules.setdefault('require', []).append('STRATA_ADAPT_FETCH=2: the PCIe share takes')
            rules.setdefault('reject', []).append('STRATA_ADAPT_FETCH is off')
    port_base = int(spec.get("port", 18120))
    load_timeout = int(spec.get("load_timeout", 1200))
    min_effect_pct = float(args.min_effect_pct if args.min_effect_pct is not None else spec.get("min_effect_pct", 2.0))
    mad_multiplier = float(args.mad_multiplier if args.mad_multiplier is not None else spec.get("mad_multiplier", 2.0))
    lock_mhz = int(args.lock_clocks or spec.get("lock_gpu_clocks_mhz") or 0)

    arm_hashes = {k: sha256_file(Path(a["exe"])) for k, a in arms.items()}
    if 'arm_sha256' in spec and arm_hashes != spec['arm_sha256']:
        ap.error('Control executables differ from their reviewed hashes')
    if 'exe_sha256' in spec and set(arm_hashes.values()) != {spec['exe_sha256']}:
        ap.error('Executable differs from the campaign manifest')
    if 'profile_sha256' in spec and sha256_file(Path(spec['base_profile'])) != spec['profile_sha256']:
        ap.error('Profile differs from the campaign manifest')
    out_dir.mkdir(parents=True, exist_ok=False)
    clocks_locked = lock_gpu_clocks(lock_mhz) if lock_mhz else False

    try:
        manifest = {
            "protocol_id": "tundra-abba-v3",
            "spec": spec,
            "arm_sha256": arm_hashes,
            "significance": {"min_effect_pct": min_effect_pct, "mad_multiplier": mad_multiplier},
            "clocks_locked_mhz": lock_mhz if clocks_locked else None,
            "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "gpu_initial": gpu_idle_check(),
        }
        store(out_dir / 'abba-manifest.json', manifest)

        runs = []
        for idx, arm_key in enumerate(seq):
            if time.strftime('%Y-%m-%d') != manifest['started_at'][:10]:
                raise ValueError('INVALID_INPUT: ABBA crossed midnight')
            if sha256_file(Path(arms[arm_key]['exe'])) != arm_hashes[arm_key]:
                raise ValueError('INVALID_INPUT: engine changed mid-run')
            verify_inputs(spec, Path(arms[arm_key]['exe']))
            run_tag = f"run-{idx+1:02d}-{arm_key}"
            r = run_one_arm(run_tag, arm_key, arms[arm_key], base_profile, prof_ov, steps, out_dir / run_tag,
                            port_base + idx, load_timeout, arm_hashes[arm_key], control)
            store(out_dir / run_tag / 'arm.json', r)
            if idx == len(seq) - 1:
                verify_inputs(spec, Path(arms[arm_key]['exe']))
            if time.strftime('%Y-%m-%d') != manifest['started_at'][:10]:
                raise ValueError('INVALID_INPUT: ABBA crossed midnight')
            runs.append(r)
            tel = r.get("gpu_telemetry") or {}
            print(
                f"DONE {run_tag}: load={r['cold_load_s']}s peak={r['gpu_peak_mib']}MiB "
                f"clk={tel.get('clock_gr_med_mhz')}MHz temp_max={tel.get('temp_max_c')}C steps={len(r['steps'])}",
                flush=True,
            )
    except BaseException as e:
        store(out_dir / 'interrupted.json', {'error': str(e), 'type': type(e).__name__})
        raise
    finally:
        if clocks_locked:
            reset_gpu_clocks()

    comparison = compare(runs, min_effect_pct, mad_multiplier)
    invalid = any(not s['quality']['passed'] for r in runs for s in r['steps'])
    mismatch = any(c.get('status') == 'INVALID_INPUT' for c in comparison.values())
    summary = {'protocol_id': 'tundra-abba-v3', 'significance': manifest['significance'],
               'runs': runs, 'comparison': comparison,
               'status': 'INVALID_INPUT' if mismatch else 'QUALITY_FAILED' if invalid else 'MEASURED'}
    store(out_dir / 'abba-summary.json', summary)
    print(json.dumps(comparison, indent=2))
    return 2 if invalid or mismatch else 0


def compare(runs, min_effect_pct=2., mad_multiplier=2.):
    by_step = {}
    for r in runs:
        for s in r["steps"]:
            by_step.setdefault(s["step"], {}).setdefault(r["arm"], []).append(s)

    comparison = {}
    for step_id, arm_map in by_step.items():
        comparison[step_id] = {}
        for ak, items in arm_map.items():
            clean = [x for x in items if x['quality']['passed']]
            if len(clean) != len(items):
                comparison[step_id][ak] = {'invalid': len(items)-len(clean), 'finishes': [x['finish_reason'] for x in items]}
                continue
            pp = robust_stats([x["prompt_per_s"] for x in items if x["prompt_per_s"] is not None])
            tg = robust_stats([x["decode_per_s"] for x in items if x["decode_per_s"] is not None])
            ttft = robust_stats([x["first_delta_s"] for x in items if x["first_delta_s"] is not None])
            comparison[step_id][ak] = {
                'wall': robust_stats([x['total_s'] for x in items]),
                'validated': all(x['quality']['validated'] for x in items),
                "pp_vals": pp["vals"],
                "pp_med": pp["med"],
                "pp_mad": pp["mad"],
                "pp_mad_pct": pp["mad_pct"],
                "pp_cv_pct": pp["cv_pct"],
                "tg_vals": tg["vals"],
                "tg_med": tg["med"],
                "tg_mad": tg["mad"],
                "tg_mad_pct": tg["mad_pct"],
                "tg_cv_pct": tg["cv_pct"],
                "ttft_vals": ttft["vals"],
                "ttft_med": ttft["med"],
                "ttft_mad": ttft["mad"],
                "answer_shas": [x["answer_sha16"] for x in items],
                "tool_shas": [x["tool_calls_sha16"] for x in items],
                "finishes": [x["finish_reason"] for x in items],
            }
        if "A" in comparison[step_id] and "B" in comparison[step_id]:
            ca, cb = comparison[step_id]["A"], comparison[step_id]["B"]
            if ca.get('invalid') or cb.get('invalid'):
                comparison[step_id]['status'] = 'QUALITY_FAILED'
                continue
            keys = ('payload_sha256', 'prompt_tokens', 'cached_tokens')
            first = arm_map['A'][0]
            if (not first['payload_sha256'] or not first['prompt_tokens'] or first['cached_tokens'] is None
                    or not 0 <= first['cached_tokens'] <= first['prompt_tokens']
                    or any(len({s[k] for s in arm_map['A'] + arm_map['B']}) != 1 for k in keys)):
                comparison[step_id]['status'] = 'INVALID_INPUT'
                continue
            pp_d = ((cb["pp_med"] - ca["pp_med"]) / ca["pp_med"] * 100.0) if ca["pp_med"] and cb["pp_med"] else None
            tg_d = ((cb["tg_med"] - ca["tg_med"]) / ca["tg_med"] * 100.0) if ca["tg_med"] and cb["tg_med"] else None
            parity = (len(set(ca["answer_shas"] + cb["answer_shas"])) == 1 and
                      len(set(ca["tool_shas"] + cb["tool_shas"])) == 1 and ca['finishes'] == cb['finishes'])
            pp_sig = classify_delta(pp_d, ca["pp_mad_pct"], cb["pp_mad_pct"], min_effect_pct, mad_multiplier)
            tg_sig = classify_delta(tg_d, ca["tg_mad_pct"], cb["tg_mad_pct"], min_effect_pct, mad_multiplier)
            wall_gain = 100 * (1 - cb['wall']['med'] / ca['wall']['med']) if ca['wall']['med'] else None
            wall = classify_delta(wall_gain, ca['wall']['mad_pct'], cb['wall']['mad_pct'], min_effect_pct, mad_multiplier)
            order = ''.join(r['arm'] for r in runs)
            comparable = (parity and ca['validated'] and cb['validated'] and len(order) >= 8
                          and order == 'ABBA' * (len(order) // 4) and len(arm_map['A']) == len(order) // 2)
            comparison[step_id]['status'] = ({'pass_gain': 'KEEP', 'regression': 'KILL'}.get(
                wall['verdict'], 'INCONCLUSIVE') if comparable else 'INCONCLUSIVE')
            comparison[step_id]["delta_B_vs_A"] = {
                'wall_pct': -wall['delta_pct'] if wall_gain is not None else None,
                'wall_threshold_pct': wall.get('threshold_pct'),
                'validated': ca['validated'] and cb['validated'],
                "pp_pct": pp_sig["delta_pct"],
                "pp_noise_floor_pct": pp_sig["noise_floor_pct"],
                "pp_verdict": pp_sig["verdict"],
                "tg_pct": tg_sig["delta_pct"],
                "tg_noise_floor_pct": tg_sig["noise_floor_pct"],
                "tg_verdict": tg_sig["verdict"],
                "exact_output_parity": parity,
            }

    return comparison


if __name__ == "__main__":
    sys.exit(main())
