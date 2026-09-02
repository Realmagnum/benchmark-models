#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Тест vision: картинка с текстом/цифрами -> распознавание."""
import base64, json, sys, urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8095/v1"
IMG = sys.argv[2] if len(sys.argv) > 2 else r"D:\!Projects\benchmark-models\scripts\test_image.png"

with open(IMG, "rb") as f:
    b64 = base64.b64encode(f.read()).decode()

payload = {
    "model": "tq3_4s",
    "messages": [{
        "role": "user",
        "content": [
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
            {"type": "text", "text": "Что на этом изображении? Назови числа и текст, которые видишь."},
        ],
    }],
    "max_tokens": 300,
    "temperature": 0.0,
}

req = urllib.request.Request(BASE + "/chat/completions",
    data=json.dumps(payload).encode(),
    headers={"Content-Type": "application/json"})
try:
    with urllib.request.urlopen(req, timeout=600) as r:
        resp = json.loads(r.read().decode())
    msg = resp["choices"][0]["message"]
    print("ОТВЕТ:", (msg.get("content") or "").strip()[:500])
    print("USAGE:", resp.get("usage"))
except Exception as e:
    print(f"ОШИБКА: {type(e).__name__}: {e}")
