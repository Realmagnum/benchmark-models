"""C16 real-context ladder without touching shared llama-server instances.

Runs one isolated server at a time on port 18110 and terminates only the
process it starts.  It records the actual chat prompt token count returned by
the server, rather than assuming a character count equals a context length.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVER = Path(r"D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12\bin\llama-server.exe")
MODEL = Path(r"D:\LMStudio\models\localweights\Qwen3.6-35B-A3B-MTP-IQ4_XS-Q8nextn-GGUF\Qwen3.6-35B-A3B-MTP-IQ4_XS-Q8nextn.gguf")
DRAFT = Path(r"D:\LMStudio\models\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf")
CORPUS = ROOT / "corpus" / "books" / "Лабиринт отражений.txt"
PORT = 18110
BASE = f"http://127.0.0.1:{PORT}"
CONTEXT = 262144
TARGETS = (65536, 131072, 196608, 245000)
OUT = ROOT / "scripts" / "c16_context_ladder_labirint.json"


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
            pass
        time.sleep(3)
    raise TimeoutError("server did not become healthy within 300 seconds")


def gpu_memory() -> str:
    return subprocess.check_output(
        ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader"], text=True
    ).strip()


def corpus_for(target: int) -> tuple[str, str]:
    source = CORPUS.read_text(encoding="cp1251")
    # Character sizing is deliberately generous; actual token usage is saved
    # from the API response and is the value used for the result table.
    # Russian prose has a shorter average token length than English.  Leave
    # headroom for the chat template and retrieval question; exact usage is
    # recorded from the server response.
    text_length = int(target * 3.2 - 2048)
    text = (source * (text_length // max(len(source), 1) + 1))[:text_length]
    marker = f"C16-NEEDLE-{target}-Ksenia-{target + 314}"
    at = len(text) // 2
    return text[:at] + f"\n\n{marker}\n\n" + text[at:], marker


def server_args(mode: str) -> list[str]:
    args = [
        str(SERVER), "-m", str(MODEL), "--fit", "on", "--fit-ctx", str(CONTEXT),
        "-c", str(CONTEXT), "-ctk", "q4_0", "-ctv", "q4_0", "-fa", "on",
        "-t", "12", "-b", "2048", "-ub", "512", "-np", "1", "--host", "127.0.0.1",
        "--port", str(PORT),
    ]
    if mode == "mtp_n3":
        return args + ["--spec-type", "draft-mtp", "--spec-draft-n-min", "1", "--spec-draft-n-max", "3"]
    if mode == "dflash_n4":
        return args + [
            "--model-draft", str(DRAFT), "--spec-type", "draft-dflash", "--spec-draft-n-min", "1",
            "--spec-draft-n-max", "4", "--spec-draft-ngl", "all",
        ]
    raise ValueError(mode)


def run_mode(mode: str) -> dict:
    log = ROOT / "scripts" / f"c16_{mode}_labirint_context_server.log"
    env = dict(os.environ)
    env["PATH"] = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;" + env["PATH"]
    with log.open("wb") as stream:
        process = subprocess.Popen(server_args(mode), stdout=stream, stderr=subprocess.STDOUT, env=env)
        try:
            wait_for_health(process)
            rows = []
            for target in TARGETS:
                archive, marker = corpus_for(target)
                started = time.monotonic()
                try:
                    reply = request(
                        "/v1/chat/completions",
                        {"messages": [
                            {"role": "system", "content": "Use only the supplied archive to answer exactly."},
                            {"role": "user", "content": archive + "\n\nReturn the exact embedded C16 needle."},
                        ], "max_tokens": 48, "temperature": 0, "seed": 7,
                         "chat_template_kwargs": {"enable_thinking": False}},
                        timeout=2400,
                    )
                    answer = reply["choices"][0]["message"].get("content", "")
                    timings = reply.get("timings", {})
                    usage = reply.get("usage", {})
                    row = {"target_tokens": target, "actual_prompt_tokens": usage.get("prompt_tokens"),
                           "passed": marker in answer, "wall_s": round(time.monotonic() - started, 2),
                           "prompt_tps": timings.get("prompt_per_second"),
                           "tg_tps": timings.get("predicted_per_second"), "vram": gpu_memory(),
                           "answer": answer[:400]}
                except Exception as exc:
                    row = {"target_tokens": target, "error": repr(exc), "vram": gpu_memory()}
                rows.append(row)
                print(mode, json.dumps(row, ensure_ascii=False), flush=True)
            return {"mode": mode, "startup_vram": gpu_memory(), "rows": rows, "server_log": str(log)}
        finally:
            process.terminate()
            try:
                process.wait(20)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def main() -> None:
    for path in (SERVER, MODEL, DRAFT, CORPUS):
        if not path.exists():
            raise SystemExit(f"missing required path: {path}")
    subprocess.run(["nvidia-smi", "--lock-gpu-clocks=2800"], check=True)
    result = {"runtime": "50f068f", "context_allocated": CONTEXT, "kv": "q4_0",
              "corpus": "corpus/books/Лабиринт отражений.txt (user supplied; cp1251)", "modes": []}
    for mode in ("mtp_n3", "dflash_n4"):
        result["modes"].append(run_mode(mode))
        OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
