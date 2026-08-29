# -*- coding: utf-8 -*-
"""QA battery against llama-server :8110. Appends markdown results."""
import json, time, urllib.request, sys, io, datetime, os

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
BASE = "http://127.0.0.1:8110/v1/chat/completions"
OUT = os.path.join(os.path.dirname(__file__), "..", "RESULTS",
                   "qa_battery_%s.md" % datetime.datetime.now().strftime("%H%M"))

QS = [
    ("RU math", "У Кости было 4 ряда по 6 яблок. Он съел 7 яблок, потом купил ещё в 3 раза больше, чем съел. Сколько теперь яблок у Кости? Дай только число и краткое объяснение.", 200),
    ("Tool-call intent", 'Ты агент с инструментом get_weather(city). Пользователь: «Какая погода в Казани?». Ответь строго JSON вида {"tool":"...","args":{...}} без пояснений.', 100),
    ("RU QA", "Кто написал «Мастера и Маргариты» и в каком году роман впервые издан полностью?", 150),
    ("JSON extract", 'Из текста «Иван Петров, 34 года, Москва» сделай JSON {"name","age","city"}. Только JSON.', 80),
    ("Coherence", "Объясни в 5 предложениях, почему контекстное окно влияет на скорость генерации токенов в LLM.", 250),
]

lines = ["# QA battery %s — model on :8110\n" % datetime.datetime.now().strftime("%F %T")]
for name, q, mt in QS:
    body = json.dumps({"model": "local", "max_tokens": mt,
                       "chat_template_kwargs": {"enable_thinking": False},
                       "messages": [{"role": "user", "content": q}]}).encode()
    req = urllib.request.Request(BASE, data=body, headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        d = json.load(urllib.request.urlopen(req, timeout=300))
        dt = time.time() - t0
        msg = d["choices"][0]["message"]
        u = d.get("usage", {})
        ct = u.get("completion_tokens", 0)
        tps = ct / dt if dt else 0
        txt = (msg.get("content") or "").strip()[:400].replace("\n", " ")
        lines.append("## %s — %.1fs, %d tok, %.1f tok/s\n%s\n" % (name, dt, ct, tps, txt))
        print(name, "OK %.1fs %.1f t/s" % (dt, tps))
    except Exception as e:
        lines.append("## %s — ERROR: %s\n" % (name, e))
        print(name, "ERROR", e)

with open(OUT, "a", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
print("saved:", OUT)
