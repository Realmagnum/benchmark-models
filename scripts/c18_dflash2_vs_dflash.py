"""C18: reproducible DFlash2 sweep and fair Q3 control comparison."""
from __future__ import annotations

import json, os, subprocess, sys, time, urllib.request
from pathlib import Path

ROOT = Path(r"D:\!Projects\benchmark-models")
OUT = ROOT / "scripts" / "c18_dflash2_vs_dflash_results.json"
SERVER = ROOT / "runtime-mainline" / "build-cu128-dflash2-v2" / "bin" / "Release" / "llama-server.exe"
MODEL = Path(r"D:\LMStudio\models\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-MTP-UD-Q3_K_XL.gguf")
DFLASH = Path(r"D:\LMStudio\models\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf")
DFLASH2 = Path(r"D:\LMStudio\models\incoai\Qwen3.6-35B-A3B-DFlash2\Qwen3.6-35B-A3B-DFlash2-Q8_0.gguf")
PORT = 18118
BASE = f"http://127.0.0.1:{PORT}"
PROMPTS = [
    "Write a Python function to compute the nth Fibonacci number and explain it.",
    "Explain the TCP three-way handshake concisely with failure cases.",
    "Write Python code that validates IPv4 addresses without external packages.",
    "Compare a list, tuple, set, and dictionary in Python with examples.",
]

def gpu():
    return subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used,clocks.current.graphics", "--format=csv,noheader"], text=True).strip()

def health(timeout=240):
    until = time.time() + timeout
    while time.time() < until:
        try:
            with urllib.request.urlopen(BASE + "/health", timeout=3) as r:
                if json.load(r).get("status") == "ok": return True
        except Exception: time.sleep(2)
    return False

def request(prompt, max_tokens=200, timeout=600):
    body = json.dumps({"prompt": prompt, "n_predict": max_tokens, "temperature": 0, "seed": 7, "cache_prompt": False}).encode()
    started = time.time()
    with urllib.request.urlopen(urllib.request.Request(BASE + "/completion", body, {"Content-Type": "application/json"}), timeout=timeout) as r: out = json.load(r)
    t = out.get("timings", {})
    return {"tg_tps": t.get("predicted_per_second"), "prompt_tps": t.get("prompt_per_second"), "generated": t.get("predicted_n"), "wall_s": round(time.time()-started, 2), "acceptance": t.get("draft_acceptance"), "content": out.get("content", "")[:300]}

def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try: proc.wait(15)
        except subprocess.TimeoutExpired: proc.kill()

def run(name, draft, nmax, ctx=65536):
    log = ROOT / "scripts" / f"c18_{name}_{ctx//1024}k.log"
    env = dict(os.environ, PATH=r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;" + os.environ["PATH"])
    args = [str(SERVER), "-m", str(MODEL), "--model-draft", str(draft), "--spec-type", "draft-dflash", "--spec-draft-n-min", "1", "--spec-draft-n-max", str(nmax), "--spec-draft-ngl", "all", "--alias", "local", "--fit", "on", "--fit-ctx", str(ctx), "-c", str(ctx), "-np", "1", "-ctk", "q4_0", "-ctv", "q4_0", "-fa", "on", "-t", "12", "-b", "2048", "-ub", "512", "--host", "127.0.0.1", "--port", str(PORT)]
    with log.open("w", encoding="utf-8") as stream:
        proc = subprocess.Popen(args, stdout=stream, stderr=subprocess.STDOUT, env=env)
        if not health():
            stop(proc)
            return {"name": name, "ctx": ctx, "nmax": nmax, "error": "server_start_failed", "log": str(log)}
        result = {"name": name, "ctx": ctx, "nmax": nmax, "startup_vram": gpu(), "runs": [], "log": str(log)}
        try:
            for prompt in PROMPTS:
                result["runs"].append(request(prompt))
            valid = [x["tg_tps"] for x in result["runs"] if x.get("tg_tps")]
            acc = [x["acceptance"] for x in result["runs"] if x.get("acceptance") is not None]
            result["mean_tg_tps"] = round(sum(valid)/len(valid), 2) if valid else None
            result["mean_acceptance"] = round(sum(acc)/len(acc), 4) if acc else None
            result["final_vram"] = gpu()
        finally:
            stop(proc)
    return result

def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if not all(x.exists() for x in (SERVER, MODEL, DFLASH, DFLASH2)): raise SystemExit("required model/runtime missing")
    subprocess.run(["nvidia-smi", "--lock-gpu-clocks=2800"], check=True)
    out = {"methodology": "Q3 target, runtime 458681e CUDA 12.8, q4_0 KV, fit context, np=1, 2800MHz, seed=7, temperature=0; four identical prompts per configuration.", "dflash2_sweep": []}
    for n in range(2, 9):
        row = run(f"dflash2_n{n}", DFLASH2, n)
        out["dflash2_sweep"].append(row); print(json.dumps({k:row.get(k) for k in ("name", "mean_tg_tps", "mean_acceptance", "error")}), flush=True)
        OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    good = [x for x in out["dflash2_sweep"] if x.get("mean_tg_tps")]
    best = max(good, key=lambda x:x["mean_tg_tps"])
    out["best_dflash2"] = best
    out["ab_64k"] = [run("dflash_n4", DFLASH, 4), run(f"dflash2_n{best['nmax']}", DFLASH2, best["nmax"])]
    out["ab_131k"] = [run("dflash_n4", DFLASH, 4, 131072), run(f"dflash2_n{best['nmax']}", DFLASH2, best["nmax"], 131072)]
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False), flush=True)

if __name__ == "__main__": main()
