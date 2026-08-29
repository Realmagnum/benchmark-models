#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Book-тест: книга целиком в system prompt, вопросы на точное цитирование
из начала/середины/конца (методика habr 921540). Верификация — grep по источнику.
Использование: python book_test.py <base_url> <model> <book.txt> [--kv-label q8_0]
"""
import json, sys, time, urllib.request

BASE = sys.argv[1]
MODEL = sys.argv[2]
BOOK = sys.argv[3]
LABEL = sys.argv[4] if len(sys.argv) > 4 else ""

QUESTIONS = [
    ("1. СЮЖЕТ (общее удержание)",
     "Summarize in 5-7 sentences the main events of the text given in the system prompt. Do not mention the system prompt."),
    ("2. ЦИТАТА ИЗ НАЧАЛА (точное цитирование)",
     "Quote verbatim, word for word, the speech from the beginning of the text in which the speaker says that it is not sufficient to observe the mysteries in the seclusion of a lodge, that they are drowsing but must act. Give the exact sentence as written, including the phrase 'we must act!'."),
    ("3. ДИАЛОГ ИЗ СЕРЕДИНЫ (поиск в контексте)",
     "Find in the text the passage where someone says: 'And then I was saying to myself all the way, How well Anísya carried herself, how well!' Describe the scene and quote the surrounding dialogue verbatim, including who spoke and what happened right before this quote."),
    ("4. ЦИТАТА ИЗ КОНЦА (удержание хвоста)",
     "Quote verbatim the dialogue in which one character says about a woman: 'She's first-rate, my dear fellow, but not for us.' Who said this, about whom, and what is the immediate context? Quote the surrounding sentences exactly as written."),
]

def chat(messages, max_tokens=700):
    payload = {"model": MODEL, "messages": messages, "max_tokens": max_tokens,
               "temperature": 0.2, "stream": False}
    req = urllib.request.Request(BASE + "/chat/completions",
        data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=1800) as r:
        resp = json.loads(r.read().decode())
    dt = time.time() - t0
    msg = resp["choices"][0]["message"]
    return (msg.get("content") or ""), dt, resp.get("usage", {})

def main():
    book = open(BOOK, encoding="utf-8").read()
    out = open(f"../downloads/booktest_{LABEL}.txt", "w", encoding="utf-8")
    print(f"=== BOOK-TEST {LABEL} | модель: {MODEL} | книга: {len(book)} симв. ===")
    out.write(f"=== BOOK-TEST {LABEL} | книга: {len(book)} симв.\n")
    msgs = [{"role": "system", "content": book}]
    for name, q in QUESTIONS:
        msgs.append({"role": "user", "content": q})
        try:
            ans, dt, usage = chat(msgs)
            pn = usage.get("prompt_tokens", "?")
            print(f"\n--- {name} ---  (prompt={pn}, {dt:.0f}s)")
            print(ans.strip())
            out.write(f"\n--- {name} --- (prompt={pn}, {dt:.0f}s)\n{ans.strip()}\n")
        except Exception as e:
            print(f"\n--- {name} --- ОШИБКА: {type(e).__name__}: {e}")
            out.write(f"\n--- {name} --- ОШИБКА: {type(e).__name__}: {e}\n")
        msgs.append({"role": "assistant", "content": ans})
    out.close()

if __name__ == "__main__":
    main()
