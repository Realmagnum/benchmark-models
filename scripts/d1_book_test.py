# -*- coding: utf-8 -*-
"""D1 v2: book-test — книга целиком + ВСЕ вопросы в одном запросе.
Один полный PP (110K ток) + одна генерация. timeout 7200s.
Сервер :8110 (baseline Q2_K_XL @256k, q8_0 KV, MTP n3, locked 2800).
"""
import json, time, urllib.request, sys, io, datetime, os

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
BASE = "http://127.0.0.1:8110/v1/chat/completions"
HERE = os.path.dirname(os.path.abspath(__file__))
BOOK = os.path.join(HERE, "..", "corpus", "pg2600_slice.txt")
OUT = os.path.join(HERE, "..", "RESULTS",
                   "2026-08-29_d1-book-test-q2xl.md")

with open(BOOK, encoding="utf-8") as f:
    book = f.read()
print("book chars:", len(book), flush=True)

SYSTEM = ("Ты — эксперт по роману «Война и мир» Л. Н. Толстого. Ниже дан полный "
          "текст фрагмента романа. Отвечай СТРОГО по этому тексту, кратко и по "
          "делу, по-русски. Не выдумывай факты, которых нет в тексте.\n\n" + book)

USER = """Ответь последовательно на 5 вопросов по приведённому тексту. Нумеруй ответы.

1. В начале текста Пьер Безухов возвращается в Петербург летом 1809 года. Какое событие масонской жизни произошло после его возвращения, что он обещал сообщить петербургским братьям и в чём был главный призыв его речи?

2. Графиня Ростова хотела устроить брак Николая с богатой наследницей. Кто эта наследница, кто её родители и каким образом графиня договорилась о браке?

3. Какие карточные игры позволяли соседям ежедневно обыгрывать графа Ростова и на какие суммы?

4. В конце текста Пьер ездит по Москве, разыскивая Анатоля Курагина. Какая новость о Курагине обсуждалась в городе, где Пьер в итоге нашёл Анатоля и что он сделал, увидев его?

5. Какой фразой графиня встретила Пьера, когда он вошёл в гостиную и увидел Анатоля? Процитируй начало её фразы."""

body = json.dumps({"model": "local", "max_tokens": 1600,
                   "temperature": 0.2,
                   "chat_template_kwargs": {"enable_thinking": False},
                   "messages": [{"role": "system", "content": SYSTEM},
                                {"role": "user", "content": USER}]}).encode()
req = urllib.request.Request(BASE, data=body,
                             headers={"Content-Type": "application/json"})
t0 = time.time()
lines = ["# D1 book-test %s — %s @ :8110\n"
         % (datetime.datetime.now().strftime("%F %T"),
            "Qwen3.6-35B-A3B-UD-Q2_K_XL (baseline, 256k, q8_0 KV, MTP n3, locked 2800)")]
lines.append("Корпус: corpus/pg2600_slice.txt (%.0f КБ, ~110K ток)" % (len(book) / 1024))
lines.append("Методика v2: книга целиком в system + 5 вопросов одним запросом "
             "(1 полный PP + 1 генерация), t=0.2, thinking off.\n")
try:
    d = json.load(urllib.request.urlopen(req, timeout=7200))
    dt = time.time() - t0
    msg = d["choices"][0]["message"]
    u = d.get("usage", {})
    pt = u.get("prompt_tokens", 0)
    ct = u.get("completion_tokens", 0)
    tps = ct / dt if dt else 0
    txt = (msg.get("content") or "").strip()
    lines.append("## Время: %.1f с | prompt=%d | gen=%d ток | общая %.2f ток/с\n"
                 % (dt, pt, ct, tps))
    lines.append("### Полный ответ модели:\n%s\n" % txt)
    print("DONE %.1fs pt=%d ct=%d %.2f t/s" % (dt, pt, ct, tps), flush=True)
    # timings от llama.cpp, если есть
    tim = d.get("timings") or (d.get("usage") or {}).get("timings")
    if tim:
        lines.append("\n### timings (llama.cpp):\n```\n%s\n```\n" % json.dumps(tim, indent=1))
except Exception as e:
    lines.append("## ERROR: %s\n" % e)
    print("ERROR", e, flush=True)

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
print("saved:", OUT)
