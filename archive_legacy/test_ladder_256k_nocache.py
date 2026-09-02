#!/usr/bin/env python3
"""Лесенка контекстов для 256k/1 слот: PP+TG на 100k/150k/200k/250k.
Использование: python test_ladder_256k.py [port] [kv_label]
Печатает строку-итог и пишет CSV-фрагмент в stdout."""
import json, sys, time, urllib.request

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8095
KV = sys.argv[2] if len(sys.argv) > 2 else "?"
BASE = f"http://127.0.0.1:{PORT}"

def call(prompt, n_predict=32, timeout=14400):
    payload = {"prompt": prompt, "n_predict": n_predict, "temperature": 0.7}
    req = urllib.request.Request(BASE + "/completion",
        data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.load(r)
    t = d.get("timings", {})
    return {"wall": round(time.time()-t0, 1), "prompt_n": t.get("prompt_n"),
            "PP": round(t.get("prompt_per_second", 0), 0),
            "TG": round(t.get("predicted_per_second", 0), 1),
            "pred_n": t.get("predicted_n")}

print(f"=== KV={KV} лесенка 100k..250k ===", flush=True)
for level in (100000, 150000, 200000, 250000):
    reps = level // 10
    # Уникальный маркер в начале — чтобы LCP-кэш не совпадал с прошлыми запросами
    import os
    big = f"LEVEL{level}_MARKER_{os.getpid()}{int(time.time())}. " + "The quick brown fox jumps over the lazy dog. " * reps
    big += "\n\nQuestion: Summarize the key points of this text."
    r = call(big, 32)
    line = (f"{KV},{r['prompt_n']},{r['PP']},{r['TG']},{r['wall']},{r['pred_n']}")
    print(f"[{level//1000}k] prompt_n={r['prompt_n']} PP={r['PP']} TG={r['TG']} wall={r['wall']}s", flush=True)
    print("CSV:" + line, flush=True)
print("DONE", flush=True)
