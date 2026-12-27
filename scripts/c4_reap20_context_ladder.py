"""C4 REAP20 real-context retrieval ladder on an isolated server."""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVER = Path(r"D:\!Projects\benchmark-models\runtime-mainline\build-cu128-dflash2-v2\bin\Release\llama-server.exe")
MODEL = Path(r"D:\LMStudio\models\barozp\Qwen3.6-28B-REAP20-A3B-GGUF\Qwen3.6-28B-REAP20-A3B-Q3_K_M.gguf")
CORPUS = ROOT / "corpus" / "books" / "Лабиринт отражений.txt"
PORT, CONTEXT = 18110, 262144
BASE = f"http://127.0.0.1:{PORT}"
TARGETS = (128000, 150000, 180000, 200000, 250000)
OUT = ROOT / "scripts" / "c4_reap20_context_ladder.json"


def request(path: str, body: dict, timeout: int) -> dict:
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.load(response)


def wait_for_health(process: subprocess.Popen[bytes]) -> None:
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"server exited with {process.returncode}")
        try:
            with urllib.request.urlopen(BASE + "/health", timeout=3) as response:
                if json.load(response).get("status") == "ok":
                    return
        except (OSError, urllib.error.URLError, json.JSONDecodeError):
            time.sleep(3)
    raise TimeoutError("server did not become healthy within 300 seconds")


def gpu_memory() -> str:
    return subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader"], text=True).strip()


def corpus_for(target: int) -> tuple[str, str]:
    source = CORPUS.read_text(encoding="cp1251")
    text_length = int(target * 3.2 - 2048)
    text = (source * (text_length // max(len(source), 1) + 1))[:text_length]
    marker = f"C4-NEEDLE-{target}-Ksenia-{target + 314}"
    at = len(text) // 2
    return text[:at] + f"\n\n{marker}\n\n" + text[at:], marker


def server_args() -> list[str]:
    return [
        str(SERVER), "-m", str(MODEL), "--fit", "on", "--fit-ctx", str(CONTEXT),
        "-c", str(CONTEXT), "-ctk", "q4_0", "-ctv", "q4_0", "-fa", "on",
        "-t", "12", "-b", "2048", "-ub", "512", "-np", "1", "--host", "127.0.0.1",
        "--port", str(PORT),
    ]


def main() -> None:
    for path in (SERVER, MODEL, CORPUS):
        if not path.exists():
            raise SystemExit(f"missing required path: {path}")
    subprocess.run(["nvidia-smi", "--lock-gpu-clocks=2800"], check=True)
    log = ROOT / "scripts" / "c4_reap20_context_server.log"
    env = dict(os.environ)
    env["PATH"] = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;" + env["PATH"]
    result = {"model": str(MODEL), "runtime": "458681e", "context_allocated": CONTEXT,
              "kv": "q4_0", "corpus": "corpus/books/Лабиринт отражений.txt (user supplied; cp1251)", "rows": []}
    with log.open("wb") as stream:
        process = subprocess.Popen(server_args(), stdout=stream, stderr=subprocess.STDOUT, env=env)
        try:
            wait_for_health(process)
            result["startup_vram"] = gpu_memory()
            for target in TARGETS:
                archive, marker = corpus_for(target)
                started = time.monotonic()
                try:
                    reply = request("/v1/chat/completions", {"messages": [
                        {"role": "system", "content": "Use only the supplied archive to answer exactly."},
                        {"role": "user", "content": archive + "\n\nReturn the exact embedded C4 needle."},
                    ], "max_tokens": 48, "temperature": 0, "seed": 7,
                    "chat_template_kwargs": {"enable_thinking": False}}, timeout=2400)
                    timings, usage = reply.get("timings", {}), reply.get("usage", {})
                    answer = reply["choices"][0]["message"].get("content", "")
                    row = {"target_tokens": target, "actual_prompt_tokens": usage.get("prompt_tokens"),
                           "passed": marker in answer, "wall_s": round(time.monotonic() - started, 2),
                           "prompt_tps": timings.get("prompt_per_second"),
                           "tg_tps": timings.get("predicted_per_second"), "vram": gpu_memory(), "answer": answer[:400]}
                except Exception as exc:
                    row = {"target_tokens": target, "error": repr(exc), "vram": gpu_memory()}
                result["rows"].append(row)
                OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
                print(json.dumps(row, ensure_ascii=False), flush=True)
            # The quality battery intentionally reuses this exact, already verified
            # server configuration; it must run before this process is terminated.
            from c4_ru_quality import main as run_ru_quality
            run_ru_quality()
        finally:
            process.terminate()
            try:
                process.wait(20)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    main()
