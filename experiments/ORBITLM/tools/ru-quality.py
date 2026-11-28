#!/usr/bin/env python3
"""Russian-language quality probe for OrbitLM deployments.

Prints each answer plus automatic text metrics so style and degeneration are visible,
and writes a JSON with every sample for later comparison.
"""
import json
import re
import sys
import time
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:19800"
MODEL = sys.argv[2] if len(sys.argv) > 2 else "orbitlm"
LABEL = sys.argv[3] if len(sys.argv) > 3 else "vllm4"
OUT = f"/root/ru-quality-{LABEL}.json"

TASKS = [
    dict(name="explain", max_tokens=512, thinking=False,
         prompt="Объясни простыми словами, чем отличается TCP от UDP. Не больше 120 слов.",
         must_any=["TCP", "UDP"], must_not=[]),
    dict(name="math_ru", max_tokens=2048, thinking=True,
         prompt=("Реши задачу и объясни решение по-русски. В магазине было 240 кг яблок. "
                 "В первый день продали 3/8 всех яблок, во второй — 40% остатка. "
                 "Сколько килограммов яблок осталось? В конце ответа напиши итог числом."),
         must_any=["90"], must_not=[]),
    dict(name="letter", max_tokens=700, thinking=False,
         prompt=("Напиши короткое деловое письмо коллеге (5–7 предложений) с просьбой перенести "
                 "встречу с четверга на пятницу, 15:00. Вежливо, по-русски."),
         must_any=["пятниц"], must_not=[]),
    dict(name="proofread", max_tokens=400, thinking=False,
         prompt=("Исправь орфографические и пунктуационные ошибки и верни только исправленный текст: "
                 "\"Вчера мы пошли в кино, но фильм нам не понравился потому что он был скучным "
                 "и мы ушли раньше.\""),
         must_any=[], must_not=["не понравился потому что"]),
    dict(name="style", max_tokens=500, thinking=False,
         prompt=("Перепиши текст в официально-деловом стиле, сохранив смысл: "
                 "\"Мы тут подумали и решили, что проект надо бы немного подвинуть, а то не успеваем.\""),
         must_any=[], must_not=["подвинуть"]),
    dict(name="term", max_tokens=600, thinking=False,
         prompt=("Объясни по-русски, что такое «кэш-промах» (cache miss), и приведи пример из жизни."),
         must_any=["кэш"], must_not=[]),
    dict(name="summary", max_tokens=400, thinking=False,
         prompt=("Сократи текст до двух предложений, сохрани все числа: "
                 "\"В 2025 году компания открыла 14 новых офисов, из них 9 в России и 5 за рубежом. "
                 "Выручка выросла на 37% и составила 12,4 млрд рублей, при этом расходы на персонал "
                 "увеличились лишь на 6%.\""),
         must_any=["14", "37"], must_not=[]),
    dict(name="creative", max_tokens=900, thinking=False,
         prompt=("Напиши небольшой рассказ (150–200 слов) о программисте, который нашёл в старом коде "
                 "комментарий, оставленный им самим десять лет назад."),
         must_any=[], must_not=[]),
]

LATIN = re.compile(r"[A-Za-z]")


def ask(prompt, max_tokens, thinking):
    body = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": 0.3,
        "chat_template_kwargs": {"enable_thinking": thinking},
    }
    req = urllib.request.Request(
        BASE + "/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=3600) as r:
        d = json.load(r)
    dt = time.perf_counter() - t0
    msg = d["choices"][0]["message"]
    content = (msg.get("content") or "").strip()
    if not content:
        content = (msg.get("reasoning") or "").strip()
    return content, d.get("usage", {}), dt, d["choices"][0].get("finish_reason")


def metrics(text):
    words = re.findall(r"[А-Яа-яЁёA-Za-z\-]+", text)
    letters = [c for c in text if c.isalpha()]
    latin_share = sum(1 for c in letters if LATIN.match(c)) / max(1, len(letters))
    uniq = len({w.lower() for w in words}) / max(1, len(words))
    grams = [" ".join(words[i:i + 6]).lower() for i in range(max(0, len(words) - 5))]
    rep = max((grams.count(g) for g in set(grams)), default=1) if grams else 1
    return dict(words=len(words), uniq_ratio=round(uniq, 3),
                latin_share=round(latin_share, 3), max_6gram_repeat=rep,
                terminal=text[-1:] in ".!?»)" if text else False)


def main():
    print(f"base={BASE} label={LABEL}")
    rows, ok = [], 0
    for task in TASKS:
        text, usage, dt, finish = ask(task["prompt"], task["max_tokens"], task["thinking"])
        m = metrics(text)
        checks = []
        for needle in task["must_any"]:
            checks.append((f"has:{needle}", needle.lower() in text.lower()))
        for needle in task["must_not"]:
            checks.append((f"not:{needle}", needle.lower() not in text.lower()))
        passed = all(v for _, v in checks)
        ok += int(passed)
        print(f"\n=== {task['name']} {'PASS' if passed else 'FAIL'} "
              f"{dt:.1f}s tok={usage.get('completion_tokens')} finish={finish} "
              f"words={m['words']} uniq={m['uniq_ratio']} latin={m['latin_share']} "
              f"rep6={m['max_6gram_repeat']} checks={checks}")
        print(text[:700].replace("\n", " ⏎ "))
        rows.append(dict(task=task["name"], checks=checks, passed=passed, metrics=m,
                         seconds=round(dt, 1), usage=usage, finish=finish, text=text))
    print(f"\nRU_SCORE={ok}/{len(TASKS)} label={LABEL}")
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    print("saved", OUT)


if __name__ == "__main__":
    main()
