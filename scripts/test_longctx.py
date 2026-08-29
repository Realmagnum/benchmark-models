#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Тест длинного контекста: большой промпт -> PP/TG, и малый запрос -> проверка стабильности.
payload пишется в файл (UTF-8), чтобы не было проблем с кодировкой в шелле."""
import json, sys, time, urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8095"
TARGET_TOKENS = int(sys.argv[2]) if len(sys.argv) > 2 else 60000

PARA = ("Информационные технологии развиваются стремительными темпами. "
        "Современные системы обработки данных требуют всё более эффективных алгоритмов, "
        "способных работать с огромными объёмами информации в реальном времени. "
        "Нейронные сети, лежащие в основе современных языковых моделей, прошли долгий "
        "путь эволюции от простых перцептронов до трансформеров с миллиардами параметров. "
        "Ключевым достижением последних лет стало создание гибридных архитектур, "
        "сочетающих линейные и полные механизмы внимания, что позволяет обрабатывать "
        "длинные последовательности без квадратичного роста вычислительных затрат. "
        "Такие модели находят применение в самых разных областях: от автоматического "
        "перевода и анализа документов до написания программного кода и автономного "
        "управления агентами. Особый интерес представляет оптимизация инференса на "
        "потребительских видеокартах, где ограничения памяти требуют применения методов "
        "квантования весов и кэша ключей-значений.\n\n")  # ~110 токенов

def post(payload, timeout=1800):
    req = urllib.request.Request(BASE + "/completion",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        resp = json.loads(r.read().decode("utf-8"))
    return resp, time.time() - t0

# 1) малый запрос — проверка, что инференс вообще работает на этом ctx
print("1) Малый запрос (проверка стабильности)...")
try:
    r, dt = post({"prompt": "Скажи 2+2.", "n_predict": 16, "temperature": 0})
    t = r.get("timings", {})
    print(f"   OK: {r.get('content','')[:40]!r} | PP {t.get('prompt_per_second','?')} t/s | TG {t.get('predicted_per_second','?')} t/s | {dt:.1f}s")
except Exception as e:
    print(f"   ОШИБКА: {type(e).__name__}: {e}")
    sys.exit(1)

# 2) большой промпт
print(f"2) Большой промпт (~{TARGET_TOKENS} ток.)...")
# 4.9 символов/токен (измерено: 145350 симв. = 29640 ток.)
n = max(1, int(TARGET_TOKENS * 4.9 / len(PARA)))
big = PARA * n
print(f"   текст: {len(big)} символов ({n} абзацев)")
try:
    r, dt = post({"prompt": big, "n_predict": 64, "temperature": 0})
    t = r.get("timings", {})
    print(f"   prompt_n={t.get('prompt_n')} | PP {t.get('prompt_per_second','?')} t/s "
          f"({t.get('prompt_ms',0)/1000:.1f}s)")
    print(f"   predicted_n={t.get('predicted_n')} | TG {t.get('predicted_per_second','?')} t/s "
          f"({t.get('predicted_ms',0)/1000:.1f}s)")
    print(f"   всё время: {dt:.1f}s | ответ: {r.get('content','')[:60]!r}")
except Exception as e:
    print(f"   ОШИБКА: {type(e).__name__}: {e}")
