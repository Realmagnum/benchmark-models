#!/usr/bin/env python3
"""Needle-in-a-haystack probe for a llama.cpp server; prints answer and timings."""
import json
import sys
import time
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:19610"
MODEL = sys.argv[2] if len(sys.argv) > 2 else "orbitlm"
TARGET_TOKENS = int(sys.argv[3]) if len(sys.argv) > 3 else 39000
CODE = "Q7X4Z"

FILLER = "Alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu. "


def build():
    chars = int(TARGET_TOKENS * 4.3)
    half = (chars // 2 // len(FILLER) + 1) * len(FILLER)
    text = (FILLER * (chars // len(FILLER) + 1))
    head, tail = text[:half], text[half:half + (chars - half)]
    return f"{head}\nThe secret access code is {CODE}.\n{tail}\n\nWhat is the secret access code? Reply with the code only."


body = {
    "model": MODEL,
    "messages": [{"role": "user", "content": build()}],
    "max_tokens": 24,
    "temperature": 0,
    "chat_template_kwargs": {"enable_thinking": False},
}
req = urllib.request.Request(
    BASE + "/v1/chat/completions",
    data=json.dumps(body).encode(),
    headers={"Content-Type": "application/json"},
)
t0 = time.perf_counter()
with urllib.request.urlopen(req, timeout=7200) as r:
    d = json.load(r)
dt = time.perf_counter() - t0
msg = d["choices"][0]["message"]
answer = (msg.get("content") or "").strip()
usage = d.get("usage", {})
print(f"prompt_tokens={usage.get('prompt_tokens')} elapsed={dt:.1f}s answer={answer[:80]!r} "
      f"hit={CODE in answer}")
