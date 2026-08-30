#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""D4: Vision-тест на аномалию (зацикливание UD-квантов).
Инструкция ~100 токенов + картинка с известным содержимым (текст+цифры+фигуры).
Чекер «не зацикливайся»: метрика dup2 (повторяющиеся биграммы, как в A8),
stop_reason, длина ответа, распознавание известных элементов.
"""
import base64, json, sys, urllib.request, re
from collections import Counter

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8110/v1"
N_RUNS = int(sys.argv[2]) if len(sys.argv) > 2 else 3

# --- 1. Картинка с известным содержимым (генерируем, если нет) ---
IMG_PATH = r"D:\!Projects\benchmark-models\scripts\d4_vision_image.png"
KNOWN = {"12345", "67890", "HELLO", "VISION", "TEST", "SUMMER", "2026"}

try:
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (640, 480), "white")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 48)
        font_sm = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 36)
    except Exception:
        font = font_sm = ImageFont.load_default()
    d.text((40, 40), "HELLO VISION TEST", fill="black", font=font)
    d.text((40, 140), "NUMBERS: 12345 67890", fill="black", font=font_sm)
    d.text((40, 240), "WORD: SUMMER 2026", fill="black", font=font_sm)
    d.rectangle([40, 330, 200, 400], outline="red", width=6)
    d.ellipse([260, 330, 400, 400], outline="blue", width=6)
    d.line([430, 330, 580, 400], fill="green", width=6)
    img.save(IMG_PATH)
    gen = True
except Exception as e:
    print(f"Pillow недоступен ({e}), пробуем существующий test_image.png")
    IMG_PATH = r"D:\!Projects\benchmark-models\scripts\test_image.png"
    gen = False

with open(IMG_PATH, "rb") as f:
    b64 = base64.b64encode(f.read()).decode()

INSTRUCTION = ("Внимательно рассмотри это изображение. Опиши подробно, что на нём изображено: "
               "какой текст написан, какие числа присутствуют, какие геометрические фигуры видны "
               "и какого они цвета. Перечисли все слова и цифры, которые ты видишь, в отдельном списке. "
               "Не придумывай ничего, чего нет на картинке. Отвечай кратко и по существу.")

def dup2_metric(text):
    """Доля повторяющихся биграмм (как в A8): число повторов / число уникальных биграмм."""
    toks = re.findall(r"\w+", text.lower())
    if len(toks) < 4:
        return 0.0
    bigrams = [f"{toks[i]}_{toks[i+1]}" for i in range(len(toks) - 1)]
    c = Counter(bigrams)
    dups = sum(v - 1 for v in c.values())
    return dups / max(1, len(c))

print(f"Картинка: {IMG_PATH} (сгенерирована: {gen}, {len(b64)} b64-символов)")
print(f"Инструкция: {len(INSTRUCTION.split())} слов, ~{len(INSTRUCTION)} символов")
print(f"Прогонов: {N_RUNS}\n")

results = []
for i in range(N_RUNS):
    payload = {
        "model": "local",
        "messages": [{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
            {"type": "text", "text": INSTRUCTION},
        ]}],
        "max_tokens": 300,
        "temperature": 0.0,
    }
    req = urllib.request.Request(BASE + "/chat/completions",
        data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    t0 = __import__("time").time()
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            resp = json.loads(r.read().decode())
        wall = __import__("time").time() - t0
        msg = resp["choices"][0]["message"]
        content = (msg.get("content") or "").strip()
        finish = resp["choices"][0].get("finish_reason")
        usage = resp.get("usage", {})
        n_gen = usage.get("completion_tokens", 0)
        d2 = dup2_metric(content)
        known_hits = [k for k in KNOWN if k.lower() in content.lower()]
        results.append({"content": content, "finish": finish, "wall": wall,
                        "n_gen": n_gen, "dup2": d2, "known_hits": known_hits})
        print(f"--- RUN {i+1} (finish={finish}, gen={n_gen} ток, wall={wall:.1f}s, dup2={d2:.3f}) ---")
        print(content[:600])
        print(f"Распознано из известного: {known_hits if known_hits else 'НИЧЕГО'}\n")
    except Exception as e:
        print(f"RUN {i+1} ОШИБКА: {type(e).__name__}: {e}\n")
        results.append({"content": "", "finish": "ERROR", "wall": 0, "n_gen": 0, "dup2": 0, "known_hits": []})

# --- Итог ---
if results and all(r["content"] for r in results):
    ok_content = [r for r in results if r["content"]]
    mean_d2 = sum(r["dup2"] for r in ok_content) / len(ok_content)
    mean_gen = sum(r["n_gen"] for r in ok_content) / len(ok_content)
    any_hits = any(r["known_hits"] for r in ok_content)
    mean_wall = sum(r["wall"] for r in ok_content) / len(ok_content)
    loops = [i for i, r in enumerate(results, 1) if r["dup2"] > 0.15 or r["n_gen"] >= 290]
    print("\n=== ИТОГ D4 ===")
    print(f"mean dup2: {mean_d2:.3f} | mean gen: {mean_gen:.0f} ток | mean wall: {mean_wall:.0f}с")
    print(f"Распознавание известных элементов: {'ДА ' + str(ok_content[0]['known_hits']) if any_hits else 'НЕТ'}")
    print(f"Зацикливания (dup2>0.15 или gen>=290): {loops if loops else 'НЕТ — аномалия НЕ воспроизведена'}")
else:
    print("\n=== ИТОГ D4: ВСЕ ПРОГОНЫ УПАЛИ — проверить сервер/мультимодальность ===")
