#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Тест кеширования KV (LCP-reuse) в llama-server: агентский паттерн.
Запросы с общим префиксом должны переиспользовать KV — префилл почти бесплатен."""
import json, sys, time, urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8095"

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
        "управления агентами.\n\n")  # ~105 токенов

def post(payload, timeout=1800):
    req = urllib.request.Request(BASE + "/completion",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        resp = json.loads(r.read().decode("utf-8"))
    return resp, time.time() - t0

def show(tag, prompt, n_predict=8):
    r, dt = post({"prompt": prompt, "n_predict": n_predict, "temperature": 0})
    t = r.get("timings", {})
    pn = t.get("prompt_n", 0)
    print(f"  {tag:38s} prompt_n={pn:6d} PP={t.get('prompt_per_second',0):8.1f} t/s "
          f"({t.get('prompt_ms',0)/1000:6.1f}s) | latency={dt:6.2f}s")
    return pn, t.get("prompt_ms", 0)

# --- Блок 1: /completion, LCP-переиспользование ---
print("=== Блок 1: LCP-кеш в /completion ===")
A = PARA * 190          # ~20k токенов — «агентский контекст»
B = PARA * 190 + "ЗАДАЧА: проанализируй и продолжи.\n"   # тот же префикс + хвост
C = PARA * 189 + "ЗАДАЧА: полностью другой финал.\n"      # почти тот же, но сдвиг
D = "Совершенно другой текст. " * 3000                   # ~10k токенов, без пересечения

print(f"  (длины: A={len(A)} симв., B={len(B)}, C={len(C)}, D={len(D)})")
p1, t1 = show("1. A (первый, полный префилл)", A)
p2, t2 = show("2. A+хвост (ожидаем reuse)", B)
p3, t3 = show("3. A-1абзац+другой (частичный)", C)
p4, t4 = show("4. D (нет пересечения)", D)
p5, t5 = show("5. A снова (полный reuse?)", A)

print("\n=== Блок 2: chat-режим, агентский паттерн ===")
def chat(messages, max_tokens=8):
    payload = {"model": "local", "messages": messages, "max_tokens": max_tokens,
               "temperature": 0, "stream": False}
    req = urllib.request.Request(BASE + "/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=1800) as r:
        resp = json.loads(r.read().decode("utf-8"))
    return resp, time.time() - t0

SYS = "Ты — агент. Инструкции: " + PARA * 90  # ~9.5k токенов system
m1 = [{"role": "system", "content": SYS}, {"role": "user", "content": "Шаг 1: осмотрись."}]
m2 = [{"role": "system", "content": SYS}, {"role": "user", "content": "Шаг 2: действуй."}]
m3 = [{"role": "system", "content": SYS}, {"role": "user", "content": "Шаг 1: осмотрись."},
      {"role": "assistant", "content": "Готов."},
      {"role": "user", "content": "Шаг 2: действуй."}]

for tag, msgs in [("chat #1 (первый)", m1), ("chat #2 (тот же system)", m2),
                  ("chat #3 (история шагов)", m3)]:
    r, dt = chat(msgs)
    u = r.get("usage", {})
    print(f"  {tag:24s} prompt_tokens={u.get('prompt_tokens',0):6d} "
          f"время={dt:6.2f}s | ответ: {r['choices'][0]['message']['content'][:30]!r}")
