#!/usr/bin/env python3
"""Streaming OpenAI-compatible speed bench for GigaChat 4 on a local server.

Works with RustingStrata (think via reasoning_effort/enable_thinking) and llama.cpp
(chat_template_kwargs.reasoning). Records TTFT, decode tok/s, token counts and server timings.

Usage:
  python3 scripts/gigachat4_bench.py http://127.0.0.1:18081 gigachat4 \
      --depth 143,512,2048,8192,32768 --tg 64 --reps 3 --out results/raw/gigachat4-speed.jsonl
"""
import argparse
import json
import subprocess
import sys
import time
import urllib.request

FILLER = ("The quick brown fox jumps over the lazy dog. " * 16).strip()


def post(base, path, payload, timeout=3600):
    req = urllib.request.Request(
        base + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    return urllib.request.urlopen(req, timeout=timeout)


def vram():
    try:
        return subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used,memory.free", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=20,
        ).stdout.strip()
    except Exception as exc:
        return "n/a (%s)" % exc


def make_prompt(tokens):
    words = FILLER.split()
    text = " ".join(words[i % len(words)] for i in range(tokens))
    return text + "\n\nSummarise the text above in one sentence."


def run_one(base, model, depth, tg, think, rep):
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": make_prompt(depth)}],
        "max_tokens": tg,
        "temperature": 0,
        "stream": True,
        "stream_options": {"include_usage": True},
        "chat_template_kwargs": {"enable_thinking": think, "reasoning": think},
    }
    if not think:
        payload["reasoning_effort"] = "none"

    t0 = time.perf_counter()
    ttft = None
    chunks = 0
    pt = ct = 0
    timings = {}
    error = None
    try:
        with post(base, "/v1/chat/completions", payload) as resp:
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
                if obj.get("timings"):
                    timings = obj["timings"]
                for ch in obj.get("choices") or []:
                    delta = ch.get("delta") or {}
                    piece = delta.get("content") or delta.get("reasoning_content")
                    if piece:
                        if ttft is None:
                            ttft = time.perf_counter() - t0
                        chunks += 1
    except Exception as exc:
        error = repr(exc)

    total = time.perf_counter() - t0
    gen = total - ttft if ttft is not None else total
    return {
        "engine": base, "model": model, "depth": depth, "tg": tg,
        "rep": rep, "think": think, "error": error,
        "ttft_s": round(ttft, 3) if ttft is not None else None,
        "total_s": round(total, 3),
        "chunks": chunks,
        "prompt_tokens": pt, "completion_tokens": ct,
        "decode_tps": round(ct / gen, 2) if gen > 0 and ct else None,
        "e2e_tps": round(ct / total, 2) if ct else None,
        "server_timings": timings,
        "vram": vram(),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("model")
    ap.add_argument("--depth", default="143,512,2048,8192,32768")
    ap.add_argument("--tg", type=int, default=64)
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--think", action="store_true")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    depths = [int(x) for x in args.depth.split(",") if x]
    rows = []
    print("server:", args.base, "model:", args.model, "think:", args.think)
    print("vram_before:", vram())
    for depth in depths:
        for rep in range(args.reps):
            row = run_one(args.base, args.model, depth, args.tg, args.think, rep)
            rows.append(row)
            print("[%5d rep %d] %s ttft=%s decode=%s tok/s prompt=%d out=%d %s" % (
                depth, rep, row["error"] or "ok", row["ttft_s"], row["decode_tps"],
                row["prompt_tokens"], row["completion_tokens"], row["vram"]))
    print("vram_after:", vram())

    if args.out:
        with open(args.out, "a", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        print("wrote", len(rows), "rows to", args.out)


if __name__ == "__main__":
    main()
