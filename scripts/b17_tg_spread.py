# -*- coding: utf-8 -*-
"""B17: разброс TG (MTP acceptance) на Q2_K_XL @256k, locked 2800, thinking off."""
import json, time, urllib.request, statistics, sys

URL = "http://127.0.0.1:8110/v1/chat/completions"
PROMPTS = [
    "Расскажи подробно об истории освоения Антарктиды: экспедиции, полярные станции, научные открытия.",
    "Объясни, как устроена электрическая передача энергии от электростанции до потребителя, со всеми этапами и потерями.",
    "Опиши жизненный цикл звезды от облака газа до белого карлика, включая все стадии.",
]

def run(prompt, n_predict=256):
    body = json.dumps({
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": n_predict,
        "temperature": 0.7,
        "chat_template_kwargs": {"enable_thinking": False},
    }).encode("utf-8")
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=600) as r:
        data = json.loads(r.read())
    dt = time.time() - t0
    u = data.get("usage", {})
    ct = u.get("completion_tokens", 0)
    return {"t_ps": ct / dt if dt else 0, "tokens": ct, "sec": round(dt, 1)}

if __name__ == "__main__":
    # прогрев
    run(PROMPTS[0], 32)
    results = []
    for i in range(9):
        p = PROMPTS[i % 3]
        r = run(p)
        r["run"] = i + 1
        results.append(r)
        print(f"run {i+1}: {r['t_ps']:.1f} t/s ({r['tokens']} tok / {r['sec']}s)", flush=True)
    vals = [r["t_ps"] for r in results]
    print(json.dumps({
        "runs": len(vals),
        "mean": round(statistics.mean(vals), 1),
        "median": round(statistics.median(vals), 1),
        "stdev": round(statistics.stdev(vals), 1),
        "min": round(min(vals), 1),
        "max": round(max(vals), 1),
        "cv_pct": round(100 * statistics.stdev(vals) / statistics.mean(vals), 1),
        "detail": [round(v, 1) for v in vals],
    }, ensure_ascii=False))
