"""C16 64k speed matrix on an isolated port and current mainline runtime."""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVER = Path(r"D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12\bin\llama-server.exe")
MODEL = Path(r"D:\LMStudio\models\localweights\Qwen3.6-35B-A3B-MTP-IQ4_XS-Q8nextn-GGUF\Qwen3.6-35B-A3B-MTP-IQ4_XS-Q8nextn.gguf")
DRAFT = Path(r"D:\LMStudio\models\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf")
PORT = 18110
BASE = f"http://127.0.0.1:{PORT}"
OUT = ROOT / "scripts" / "c16_speed_matrix_50f068f.json"
PROMPTS = (
    "Write a Python function to compute the nth Fibonacci number and explain it.",
    "Explain in detail how TCP three-way handshake works.",
    "Write a regex to validate IPv4 addresses in Python.",
    "Describe the main data structures in Python and their use cases.",
)


def health(process: subprocess.Popen[bytes]) -> None:
    for _ in range(100):
        if process.poll() is not None:
            raise RuntimeError(f"server exited {process.returncode}")
        try:
            with urllib.request.urlopen(BASE + "/health", timeout=3) as response:
                if json.load(response).get("status") == "ok":
                    return
        except OSError:
            pass
        time.sleep(3)
    raise TimeoutError("server readiness timeout")


def gpu() -> str:
    return subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader"], text=True).strip()


def arguments(mode: str, nmax: int | None) -> list[str]:
    result = [str(SERVER), "-m", str(MODEL), "--fit", "on", "--fit-ctx", "65536", "-c", "65536",
              "-ctk", "q4_0", "-ctv", "q4_0", "-fa", "on", "-t", "12", "-b", "2048", "-ub", "512",
              "-np", "1", "--host", "127.0.0.1", "--port", str(PORT)]
    if mode == "mtp":
        return result + ["--spec-type", "draft-mtp", "--spec-draft-n-min", "1", "--spec-draft-n-max", str(nmax)]
    if mode == "dflash":
        return result + ["--model-draft", str(DRAFT), "--spec-type", "draft-dflash", "--spec-draft-n-min", "1",
                         "--spec-draft-n-max", "4", "--spec-draft-ngl", "all"]
    return result


def run(name: str, mode: str, nmax: int | None) -> dict:
    log = ROOT / "scripts" / f"c16_{name}_50f068f.log"
    env = dict(os.environ, PATH=r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;" + os.environ["PATH"])
    with log.open("wb") as stream:
        process = subprocess.Popen(arguments(mode, nmax), stdout=stream, stderr=subprocess.STDOUT, env=env)
        try:
            health(process)
            rows = []
            for prompt in PROMPTS:
                body = json.dumps({"prompt": prompt, "n_predict": 200, "temperature": 0, "seed": 7, "cache_prompt": False}).encode()
                started = time.monotonic()
                request = urllib.request.Request(BASE + "/completion", body, {"Content-Type": "application/json"})
                with urllib.request.urlopen(request, timeout=300) as response:
                    reply = json.load(response)
                timing = reply.get("timings", {})
                rows.append({"tg_tps": timing.get("predicted_per_second"), "tokens": timing.get("predicted_n"),
                             "draft_n": timing.get("draft_n"), "accepted_n": timing.get("draft_n_accepted"),
                             "wall_s": round(time.monotonic() - started, 2)})
            return {"name": name, "startup_vram": gpu(), "runs": rows,
                    "mean_tg_tps": round(sum(row["tg_tps"] for row in rows) / len(rows), 2), "server_log": str(log)}
        finally:
            process.terminate()
            try:
                process.wait(20)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def main() -> None:
    subprocess.run(["nvidia-smi", "--lock-gpu-clocks=2800"], check=True)
    result = {"runtime": "50f068f", "context": 65536, "kv": "q4_0", "results": []}
    for name, mode, nmax in (("baseline", "baseline", None), ("mtp_n2", "mtp", 2), ("mtp_n3", "mtp", 3),
                             ("mtp_n4", "mtp", 4), ("mtp_n5", "mtp", 5), ("dflash_n4", "dflash", 4)):
        item = run(name, mode, nmax)
        result["results"].append(item)
        OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"name": name, "mean_tg_tps": item["mean_tg_tps"]}), flush=True)


if __name__ == "__main__":
    main()
