#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Тестовый харнесс для Qwen3.6-35B-A3B-TQ3_4S (TurboQuant).
QA-набор из карточки модели + замеры скорости.
Использование: python test_qa.py <base_url> [--reasoning on|off]
"""
import json, sys, time, urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8095/v1"
REASONING = "off"
if "--reasoning" in sys.argv:
    REASONING = sys.argv[sys.argv.index("--reasoning") + 1]

QA = [
    ("Столица Франции", ("Paris", "Париж")),
    ("2 + 2", ("4",)),
    ("Python: развернуть строку 'hello'", ("olleh",)),
    ("Что вызывает гравитацию?", ("mass", "масс")),
    ("Когда закончилась Вторая мировая война?", ("1945",)),
    ("Первые 3 простых числа", ("2, 3, 5", "2,3,5")),
    ("Температура кипения воды", ("100",)),
    ("Кто написал 'Ромео и Джульетту'?", ("Shakespeare", "Шекспир")),
    ("Самая большая планета Солнечной системы", ("Jupiter", "Юпитер")),
    ("Переведи 'hello' на испанский", ("Hola",)),
]

def call(messages, max_tokens=200, temperature=0.0, tools=None, extra=None):
    payload = {
        "model": "tq3_4s",
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": False,
    }
    if tools:
        payload["tools"] = tools
    if extra:
        payload.update(extra)
    req = urllib.request.Request(BASE + "/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=600) as r:
        resp = json.loads(r.read().decode())
    dt = time.time() - t0
    return resp, dt

def main():
    print(f"=== QA-тест ({len(QA)} вопросов), reasoning={REASONING} ===")
    ok = 0
    for q, needle in QA:
        try:
            resp, dt = call([{"role": "user", "content": q}], extra={"reasoning_effort": "low"} if REASONING == "on" else None)
            msg = resp["choices"][0]["message"]
            text = (msg.get("reasoning_content") or "") + (msg.get("content") or "")
            hit = any(n.lower() in text.lower() for n in needle)
            ok += 1 if hit else 0
            print(f"  [{'OK ' if hit else 'FAIL'}] {q[:42]:44s} -> {text.strip()[:80]!r} ({dt:.1f}s)")
        except Exception as e:
            print(f"  [ERR ] {q[:42]:44s} -> {type(e).__name__}: {e}")
    print(f"ИТОГ: {ok}/{len(QA)}")

if __name__ == "__main__":
    main()
