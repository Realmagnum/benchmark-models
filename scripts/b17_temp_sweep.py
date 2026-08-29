# -*- coding: utf-8 -*-
"""B17 (остаток): влияние temperature на TG/acceptance, Q2_K_XL @256k locked 2800."""
import json, time, urllib.request, statistics

URL = "http://127.0.0.1:8110/v1/chat/completions"
PROMPTS = [
    "Расскажи подробно об истории освоения Антарктиды: экспедиции, полярные станции, научные открытия.",
    "Объясни, как устроена электрическая передача энергии от электростанции до потребителя, со всеми этапами и потерями.",
    "Опиши жизненный цикл звезды от облака газа до белого карлика, включая все стадии.",
]
TEMPS = [0.0, 0.5, 0.7, 1.0, 1.3]
RUNS = 5
N_PREDICT = 256

def run(prompt, temp, n_predict=256):
    body = json.dumps({
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": n_predict,
        "temperature": temp,
        "chat_template_kwargs": {"enable_thinking": False},
    }).encode("utf-8")
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=600) as r:
        data = json.loads(r.read())
    dt = time.time() - t0
    ct = data.get("usage", {}).get("completion_tokens", 0)
    return ct / dt if dt else 0

if __name__ == "__main__":
    run(PROMPTS[0], 32 and 0.7, 32)  # прогрев
    out = {}
    for t in TEMPS:
        vals = []
        for i in range(RUNS):
            v = run(PROMPTS[i % len(PROMPTS)], t)
            vals.append(v)
            print(f"T={t} run {i+1}: {v:.1f} t/s", flush=True)
        out[str(t)] = {
            "mean": round(statistics.mean(vals), 1),
            "median": round(statistics.median(vals), 1),
            "stdev": round(statistics.stdev(vals), 1),
            "min": round(min(vals), 1),
            "max": round(max(vals), 1),
            "detail": [round(v, 1) for v in vals],
        }
        print(f"== T={t}: mean {out[str(t)]['mean']} ± {out[str(t)]['stdev']}", flush=True)
    print(json.dumps(out, ensure_ascii=False, indent=1))
