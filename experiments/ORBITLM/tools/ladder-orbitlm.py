#!/usr/bin/env python3
"""Context-fill ladder: measures prefill and decode at growing prompt sizes."""
import json
import sys
import time
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:18080"
MODEL = sys.argv[2] if len(sys.argv) > 2 else "orbitlm"
SIZES = [int(x) for x in (sys.argv[3].split(",") if len(sys.argv) > 3 else ["4000", "8000", "16000", "24000", "32000"])]

FILLER = ("Alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu. ")


def build(tokens):
    # ~4.3 characters per token for this Qwen tokenizer on English filler.
    # A unique salt prefix prevents prompt-cache reuse from inflating prefill.
    salt = f"[run {time.time_ns()}] "
    chars = int(tokens * 4.3)
    text = (FILLER * (chars // len(FILLER) + 1))[:chars]
    return salt + text + "\n\nReply with the single word OK."


def run(target):
    body = {
        "model": MODEL,
        "messages": [{"role": "user", "content": build(target)}],
        "max_tokens": 16,
        "temperature": 0,
        "stream": True,
        "stream_options": {"include_usage": True},
        "chat_template_kwargs": {"enable_thinking": False},
    }
    req = urllib.request.Request(
        BASE + "/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.perf_counter()
    ttft = None
    pt = ct = 0
    with urllib.request.urlopen(req, timeout=3600) as resp:
        for raw in resp:
            line = raw.decode().strip()
            if not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if payload == "[DONE]":
                break
            obj = json.loads(payload)
            usage = obj.get("usage") or {}
            pt = usage.get("prompt_tokens") or pt
            ct = usage.get("completion_tokens") or ct
            for ch in obj.get("choices") or []:
                delta = ch.get("delta") or {}
                if delta.get("content") and ttft is None:
                    ttft = time.perf_counter() - t0
    total = time.perf_counter() - t0
    prefill = (ttft or total) or 1e-9
    print(f"target={target:>6} prompt_tokens={pt:>6} ttft={prefill:7.2f}s "
          f"prefill_tps={pt / prefill:8.0f} total={total:7.2f}s completion={ct}")


if __name__ == "__main__":
    print(f"base={BASE} model={MODEL}")
    for size in SIZES:
        try:
            run(size)
        except Exception as exc:
            print(f"target={size:>6} FAILED {type(exc).__name__}: {str(exc)[:160]}")
            break
