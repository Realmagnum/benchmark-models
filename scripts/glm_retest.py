#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GLM-ретест на новом билде: PP/TG на d0 и на глубине ~32k.
Повторяет методику glm_flash_test (d0 TG=25, PP=85-118; @32k TG=3.5 — катастрофа).
Уникальный маркер против LCP-кэша. Использование: python glm_retest.py [port]
"""
import json, os, sys, time, urllib.request

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8110
BASE = f"http://127.0.0.1:{PORT}"

def call(prompt, n_predict=64, timeout=3600):
    payload = {"prompt": prompt, "n_predict": n_predict, "temperature": 0.7, "stream": False,
               "cache_prompt": False}
    req = urllib.request.Request(BASE + "/completion",
        data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.load(r)
    t = d.get("timings", {})
    return {"wall": round(time.time()-t0, 1), "prompt_n": t.get("prompt_n"),
            "PP": round(t.get("prompt_per_second", 0), 1),
            "TG": round(t.get("predicted_per_second", 0), 1),
            "pred_n": t.get("predicted_n")}

marker = f"GLMRETEST_{os.getpid()}{int(time.time())}"

# 1) d0: короткий промпт
r0 = call("Напиши краткое эссе о пользе чтения.\n", n_predict=64)
print(f"d0: prompt_n={r0['prompt_n']} PP={r0['PP']} TG={r0['TG']} wall={r0['wall']}s pred_n={r0['pred_n']}", flush=True)

# 2) глубина ~32k: длинный префикс (уникальный маркер в начале)
reps = 32000 // 10
big = f"{marker}. " + "The quick brown fox jumps over the lazy dog. " * reps
big += "\n\nQuestion: Summarize the key points of this text in Russian."
r1 = call(big, n_predict=64)
print(f"@32k: prompt_n={r1['prompt_n']} PP={r1['PP']} TG={r1['TG']} wall={r1['wall']}s pred_n={r1['pred_n']}", flush=True)
print("DONE", flush=True)
