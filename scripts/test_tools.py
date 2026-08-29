#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tool-call тесты (по мотивам карточки): базовый триггер, цикл tool->final, мультишаг."""
import json, sys, urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8095/v1"

TOOLS = [{
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "Получить текущую погоду в городе",
        "parameters": {
            "type": "object",
            "properties": {"city": {"type": "string", "description": "Название города"}},
            "required": ["city"],
        },
    },
}, {
    "type": "function",
    "function": {
        "name": "add_numbers",
        "description": "Сложить два числа",
        "parameters": {
            "type": "object",
            "properties": {"a": {"type": "number"}, "b": {"type": "number"}},
            "required": ["a", "b"],
        },
    },
}]

def call(messages, tools=True, max_tokens=512):
    payload = {"model": "tq3_4s", "messages": messages, "max_tokens": max_tokens,
               "temperature": 0.2, "stream": False}
    if tools:
        payload["tools"] = TOOLS
    req = urllib.request.Request(BASE + "/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read().decode())

def summarize(resp):
    m = resp["choices"][0]["message"]
    tc = m.get("tool_calls")
    return m.get("content") or "", [f"{t['function']['name']}({t['function']['arguments']})" for t in tc] if tc else []

def main():
    print("=== Tool-call тесты ===")
    tests = [
        ("1. Триггер: вызови get_weather для Москвы", None),
        ("2. Нет вызова для простого вопроса: 2+2?", None),
        ("3. Мультишаг: сложи 12345 и 67890 через add_numbers, потом умножь результат на 2 (без инструмента)", None),
    ]
    for name, _ in tests:
        try:
            resp = call([{"role": "user", "content": name.split(": ", 1)[1]}])
            content, calls = summarize(resp)
            print(f"  {name}")
            print(f"    content: {content.strip()[:100]!r}")
            print(f"    tool_calls: {calls}")
            # цикл: если есть вызов — отдаём результат
            if calls:
                m = resp["choices"][0]["message"]
                msgs = [{"role": "user", "content": name.split(": ", 1)[1]}, m]
                for tc in m["tool_calls"]:
                    fn = tc["function"]
                    args = json.loads(fn["arguments"] or "{}")
                    if fn["name"] == "add_numbers":
                        res = str(args["a"] + args["b"])
                    elif fn["name"] == "get_weather":
                        res = '{"temp": 22, "condition": "sunny"}'
                    else:
                        res = "{}"
                    msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": res})
                resp2 = call(msgs)
                c2, calls2 = summarize(resp2)
                print(f"    после tool-ответа: {c2.strip()[:100]!r}, повторные вызовы: {calls2}")
        except Exception as e:
            print(f"  {name}: ОШИБКА {type(e).__name__}: {e}")

if __name__ == "__main__":
    main()
