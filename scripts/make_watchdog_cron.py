#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Создание крон-задания-сторожа для автономной сессии бенчмаркинга."""
import sys, os
sys.path.insert(0, r"C:\Users\realmagnum\AppData\Local\hermes\hermes-agent")
os.environ.setdefault("HERMES_HOME", r"C:\Users\realmagnum\AppData\Local\hermes")

from cron.jobs import create_job

PROMPT = (
    "СТОРОЖ автономной сессии бенчмаркинга LLM (srv-test). "
    "1) Прочитай D:\\!Projects\\benchmark-models\\docs\\LOG-autonomous.md — там план, состояние и очередь задач автономной итерации. "
    "2) Проверь живость: `curl -s -m 3 http://127.0.0.1:8110/health`, `tasklist | grep -i llama`, `nvidia-smi --query-gpu=memory.used --format=csv,noheader`. "
    "3) Если тестовый сервер упал или лог LOG-autonomous.md не обновлялся более 90 минут — считай сессию прерванной: перезапусти сервер по конфигу из LOG-autonomous.md (обязательно `nvidia-smi --lock-gpu-clocks=2800` перед замерами!) и продолжи выполнение очереди задач из LOG-autonomous.md и docs/TASKS.md (раздел B). "
    "4) Если всё работает — ничего не делай, ответь одной строкой 'OK: сессия активна'. "
    "5) Все результаты дописывай в LOG-autonomous.md с датой/временем. Не трогай прод-сессию gemma на :8089."
)

job = create_job(
    name="bench-watchdog-autonomous",
    prompt=PROMPT,
    schedule="0 * * * *",
    workdir=r"D:\!Projects\benchmark-models",
)
print("created:", job["id"], "| next_run:", job["next_run_at"])
