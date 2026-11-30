#!/usr/bin/env python3
"""OpenAI-compatible bench client for maya-ik2 (INKLING2 experiment).

Measures cold/warm request latency, TTFT, prefill and decode from server
usage, and verifies NIAH codes placed at three depths of a long prompt.
Writes one JSON object per request to <out>/requests.jsonl.
"""
import argparse
import json
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

import psutil

SENTENCES = [
    "The quiet harbor held a dozen small boats at anchor.",
    "A paper map lay open across the wooden table.",
    "Morning light crossed the floor in narrow bands.",
    "She counted the pages before closing the notebook.",
    "The old clock kept time without any hurry.",
    "Rain tapped softly against the kitchen window.",
    "A narrow path wound upward through the pines.",
    "Every doorway led to a room full of papers.",
    "The kettle cooled while the discussion continued.",
    "Blue markers marked the places worth revisiting.",
    "Wind moved the curtains and then grew still.",
    "He wrote the number down and checked it twice.",
    "A folded letter rested beside the empty cup.",
    "The street outside was quiet after midnight.",
    "Small stones covered the edge of the garden.",
    "The lamp made a circle of warm light on the desk.",
]


def post_json(base, path, payload, timeout=7200):
    req = urllib.request.Request(
        base + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    return urllib.request.urlopen(req, timeout=timeout)


def gpu_state():
    """One query for VRAM and SM/memory clocks; system RAM from psutil."""
    vram = sm = memclk = None
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used,clocks.sm,clocks.mem",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=15,
        ).stdout.strip().splitlines()[0].split(",")
        vram = int(out[0])
        sm = int(out[1]) if len(out) > 1 and out[1].strip().isdigit() else None
        memclk = int(out[2]) if len(out) > 2 and out[2].strip().isdigit() else None
    except Exception:
        pass
    try:
        ram = int(psutil.virtual_memory().used / (1 << 20))
    except Exception:
        ram = None
    return {"vram": vram, "ram": ram, "sm": sm, "memclk": memclk}


def vram_mib():
    return gpu_state()["vram"]


def filler(nchars, salt):
    parts = []
    total = 0
    i = 0
    while total < nchars:
        s = SENTENCES[i % len(SENTENCES)]
        parts.append(s)
        total += len(s) + 1
        i += 1
    return salt + " ".join(parts)[:nchars]


def make_messages(target, seed):
    salt = f"[session {seed}] "
    codes = [f"K{(seed + k * 7919) % 1000000:06d}" for k in range(3)]
    # One calibration tokenises a short sample; prompts are built to the
    # requested depth, then verified with the server's own tokenizer.
    sample = filler(4200, salt)
    with post_json(BASE, "/tokenize", {"content": sample}) as r:
        cpl = json.load(r)["count"] / len(sample)  # tokens per character
    chars = int(target / cpl)  # characters needed for the requested token depth
    a = filler(chars // 3, salt)
    b = filler(chars // 3, " [middle] ")
    c = filler(chars // 3, " [tail] ")
    body = (
        a + f"\nFACT_ONE: {codes[0]} END_FACT.\n" + b
        + f"\nFACT_TWO: {codes[1]} END_FACT.\n" + c
        + f"\nFACT_THREE: {codes[2]} END_FACT.\n"
        + "Reply with the three FACT codes in order, separated by commas. Output only the codes."
    )
    msgs = [{"role": "user", "content": body}]
    with post_json(BASE, "/tokenize", {"messages": msgs}) as r:
        exact = json.load(r)["count"]
    return msgs, codes, exact


def run_one(base, model, label, target, out, max_tokens=64, ablate=None, seed=None):
    global BASE
    BASE = base
    seed = seed if seed is not None else time.time_ns() % 100000000
    messages, codes, exact = make_messages(target, seed)
    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": 0,
        "reasoning_effort": "none",
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    if ablate is not None:
        payload["ablate"] = ablate

    start_state = gpu_state()
    peak = {
        "vram": start_state["vram"] or 0,
        "ram": start_state["ram"] or 0,
        "sm": [],
        "memclk": [],
    }

    def sampler(stop):
        while not stop.is_set():
            st = gpu_state()
            if st["vram"]:
                peak["vram"] = max(peak["vram"], st["vram"])
            if st["ram"]:
                peak["ram"] = max(peak["ram"], st["ram"])
            if st["sm"]:
                peak["sm"].append(st["sm"])
            if st["memclk"]:
                peak["memclk"].append(st["memclk"])
            stop.wait(1.0)

    stop = threading.Event()
    th = threading.Thread(target=sampler, args=(stop,), daemon=True)
    th.start()
    t0 = time.perf_counter()
    ttft = None
    chunk_count = 0
    answer = ""
    reasoning = ""
    pt = ct = 0
    error = None
    finish = None
    try:
        with post_json(base, "/v1/chat/completions", payload) as resp:
            for raw in resp:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                body = line[5:].strip()
                if body == "[DONE]":
                    break
                obj = json.loads(body)
                usage = obj.get("usage") or {}
                pt = usage.get("prompt_tokens") or pt
                ct = usage.get("completion_tokens") or ct
                for ch in obj.get("choices") or []:
                    finish = ch.get("finish_reason") or finish
                    d = ch.get("delta") or {}
                    piece = d.get("content") or ""
                    rpiece = d.get("reasoning_content") or ""
                    if (piece or rpiece) and ttft is None:
                        ttft = time.perf_counter() - t0
                    answer += piece
                    reasoning += rpiece
                    chunk_count += 1
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
    finally:
        stop.set()
    total = time.perf_counter() - t0
    gen = max(1e-6, total - (ttft or total))
    retrieval = all(code in answer for code in codes)
    rec = {
        "label": label, "target_tokens": target, "actual_prompt_tokens": pt or exact,
        "tokenizer_count": exact, "completion_tokens": ct, "ttft_s": round(ttft, 3) if ttft else None,
        "total_s": round(total, 3), "decode_tps": round(ct / gen, 2) if ct else None,
        "prefill_tps": round((pt or exact) / (ttft or total), 1) if (ttft or total) else None,
        "chunks": chunk_count, "vram_start_mib": start_state["vram"],
        "vram_peak_mib": peak["vram"] or None, "ram_peak_mib": peak["ram"] or None,
        "gpu_clock_sm_mhz": [min(peak["sm"]), max(peak["sm"])] if peak["sm"] else None,
        "gpu_clock_mem_mhz": [min(peak["memclk"]), max(peak["memclk"])] if peak["memclk"] else None,
        "retrieval_ok": retrieval,
        "codes": codes, "answer": answer[:600], "reasoning_head": reasoning[:200],
        "finish_reason": finish, "error": error, "ablate": ablate, "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    Path(out).mkdir(parents=True, exist_ok=True)
    with open(Path(out) / "requests.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"[{label}] target={target} prompt={rec['actual_prompt_tokens']} "
          f"ttft={rec['ttft_s']} decode={rec['decode_tps']} prefill={rec['prefill_tps']} "
          f"retrieval={retrieval} vram={rec['vram_peak_mib']} ram={rec['ram_peak_mib']} "
          f"sm={rec['gpu_clock_sm_mhz']} err={error}", flush=True)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:18120")
    ap.add_argument("--model", default="inkling-2-mini")
    ap.add_argument("--out", required=True)
    ap.add_argument("--mode", choices=["smoke", "short", "ladder"], default="ladder")
    ap.add_argument("--sizes", default="256,1024,4096,16384,32768,65536,98304,131072,196608,262144")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--max-tokens", type=int, default=64)
    ap.add_argument("--ablate", choices=["on", "off", "none"], default="none")
    a = ap.parse_args()
    global BASE
    BASE = a.base
    sizes = [int(x) for x in a.sizes.split(",") if x]
    if a.mode == "smoke":
        # Two identical short requests: load/generation/API-format check only.
        # Ablation is compared by separate server profiles, not by a request field.
        for i in range(2):
            run_one(a.base, a.model, f"smoke-{i}", 128, a.out, 96)
    else:
        for size in sizes:
            for rep in range(a.repeats):
                ablate = {"on": True, "off": False, "none": None}[a.ablate]
                run_one(a.base, a.model, f"{a.mode}-{size}-r{rep}", size, a.out,
                        a.max_tokens, ablate=ablate)


if __name__ == "__main__":
    main()
