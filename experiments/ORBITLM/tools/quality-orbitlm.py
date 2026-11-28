#!/usr/bin/env python3
"""Deterministic quality probe for the OrbitLM deployments (thinking mode)."""
import json
import re
import sys
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:18200"
MODEL = sys.argv[2] if len(sys.argv) > 2 else "orbitlm"

CASES = [
    ("mul", "Сколько будет 17 умножить на 23? В конце ответа напиши итог в виде числа.", "391", "num"),
    ("word", "У Ани 3 коробки по 12 карандашей, 5 карандашей она отдала. Сколько осталось? В конце ответа напиши итог числом.", "31", "num"),
    ("primes", "Чему равна сумма всех простых чисел меньше 20? В конце ответа напиши итог числом.", "77", "num"),
    ("ru_math", "Поезд едет 3 часа со скоростью 80 км/ч, затем ещё 2 часа со скоростью 60 км/ч. Какой путь он прошёл? В конце ответа напиши итог числом километров.", "360", "num"),
    ("think", "Найди наибольшее двузначное число, которое при делении на 7 даёт остаток 3. В конце ответа напиши итог числом.", "94", "num"),
    ("logic", "Все розы — цветы. Некоторые цветы быстро вянут. Следует ли из этого, что некоторые розы быстро вянут? В конце ответа напиши одно слово: да или нет.", "нет", "word"),
]


def ask(text):
    body = {
        "model": MODEL,
        "messages": [{"role": "user", "content": text}],
        "max_tokens": 3072,
        "temperature": 0,
        "chat_template_kwargs": {"enable_thinking": True},
    }
    req = urllib.request.Request(
        BASE + "/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=3600) as r:
        d = json.load(r)
    msg = d["choices"][0]["message"]
    content = (msg.get("content") or "").strip()
    reasoning = (msg.get("reasoning") or msg.get("reasoning_content") or "").strip()
    if not content:
        content = reasoning
    return content, d.get("usage", {}), d["choices"][0].get("finish_reason")


def grade(kind, expect, text):
    tail = text[-300:]
    if kind == "num":
        found = re.findall(r"\d+", tail.replace("\u00a0", ""))
        return bool(found) and found[-1] == expect
    return expect in tail.lower()


def main():
    print(f"base={BASE} model={MODEL}")
    ok = 0
    for name, prompt, expect, kind in CASES:
        content, usage, finish = ask(prompt)
        hit = grade(kind, expect, content)
        ok += int(hit)
        tail = " ".join(content.split())[-110:]
        print(f"[{name}] {'PASS' if hit else 'FAIL'} expect={expect} finish={finish} "
              f"completion={usage.get('completion_tokens')} tail={tail!r}")
    print(f"score={ok}/{len(CASES)}")


if __name__ == "__main__":
    main()
