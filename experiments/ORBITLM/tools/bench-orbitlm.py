#!/usr/bin/env python3
"""Minimal OpenAI-compatible benchmark for a local vLLM server."""
import json
import subprocess
import sys
import time
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:18080"
MODEL = sys.argv[2] if len(sys.argv) > 2 else "orbitlm"
FILLER = ("The quick brown fox jumps over the lazy dog. " * 12).strip()


def post(path, payload):
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    return urllib.request.urlopen(req, timeout=3600)


def vram():
    try:
        return subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used,memory.free", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=20,
        ).stdout.strip()
    except Exception as exc:  # pragma: no cover
        return f"n/a ({exc})"


def prompt_of(tokens):
    return (FILLER + " ") * max(1, tokens // len(FILLER.split()))


def messages(tokens, thinking):
    return [
        {"role": "user",
         "content": prompt_of(tokens) + "\n\nSummarise the text above in one sentence."}
    ], {"enable_thinking": thinking}


def bench_nonstream(name, prompt_tokens, max_tokens, thinking=False):
    msgs, tmpl = messages(prompt_tokens, thinking)
    payload = {
        "model": MODEL, "messages": msgs, "max_tokens": max_tokens,
        "temperature": 0, "chat_template_kwargs": tmpl,
    }
    t0 = time.perf_counter()
    with post("/v1/chat/completions", payload) as resp:
        data = json.load(resp)
    dt = time.perf_counter() - t0
    usage = data.get("usage", {})
    pt, ct = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
    choice = (data.get("choices") or [{}])[0]
    msg = choice.get("message", {})
    answer = (msg.get("content") or "").strip()
    reason = (msg.get("reasoning_content") or msg.get("reasoning") or "").strip()
    if name == "short-128":
        print(f"  answer[:160]={answer[:160]!r}")
        print(f"  reasoning[:120]={reason[:120]!r}")
    print(f"[{name}] latency={dt:.2f}s prompt_tokens={pt} completion_tokens={ct} "
          f"e2e_output_tps={ct / dt if dt else 0:.2f} finish={choice.get('finish_reason')}")
    return dt, pt, ct


def bench_stream(name, prompt_tokens, max_tokens, thinking=False):
    msgs, tmpl = messages(prompt_tokens, thinking)
    payload = {
        "model": MODEL, "messages": msgs, "max_tokens": max_tokens,
        "temperature": 0, "stream": True, "stream_options": {"include_usage": True},
        "chat_template_kwargs": tmpl,
    }
    t0 = time.perf_counter()
    ttft = None
    chunks = 0
    pt = ct = 0
    with post("/v1/chat/completions", payload) as resp:
        for raw in resp:
            line = raw.decode().strip()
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
                delta = ch.get("delta") or {}
                if delta.get("content") or delta.get("reasoning_content"):
                    if ttft is None:
                        ttft = time.perf_counter() - t0
                    chunks += 1
    total = time.perf_counter() - t0
    gen = total - (ttft or total)
    print(f"[{name}] ttft={ttft if ttft is None else round(ttft, 3)}s total={total:.2f}s "
          f"chunks={chunks} prompt_tokens={pt} completion_tokens={ct} "
          f"decode_tps={ct / gen if gen > 0 and ct else 0:.2f}")
    return ttft


if __name__ == "__main__":
    print("server:", BASE, "model:", MODEL)
    print("vram_before:", vram())
    bench_stream("stream-short-nothink", 120, 96)
    bench_nonstream("short-128", 120, 96)
    bench_nonstream("short-128-think", 120, 256, thinking=True)
    bench_nonstream("mid-2k", 2000, 96)
    bench_nonstream("long-8k", 8000, 64)
    print("vram_after:", vram())
