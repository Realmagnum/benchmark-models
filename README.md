# benchmark-models

Лаборатория тестирования локальных LLM на стенде **srv-test** (RTX 4060 Ti 16GB / 64GB RAM / Windows).
Стартовая точка — Qwen3.6-35B-A3B-TQ3_4S (2026-08-17). Каждая следующая модель тестируется по единой методике.

## Структура

```
benchmark-models/
├── README.md                  ← этот навигатор
├── docs/
│   ├── METHODOLOGY.md         ← алгоритм тестирования ЛЮБОЙ модели (шаги 0–10)
│   ├── RIG.md                 ← стенд, софт, ограничения, грабли
│   ├── FINDINGS.md            ← накопленные выводы/исключения (обновлять при каждой модели)
│   ├── TASKS.md               ← очередь проверок: гипотезы, вариации, новые модели (A–E)
│   └── RESULTS/               ← отчёты по моделям: YYYY-MM-DD_<model>.md
├── templates/
│   └── model-report.md        ← шаблон отчёта для новой модели
├── scripts/                   ← тестовые скрипты (модельно-независимые)
│   ├── run_battery.sh         ← прогон ВСЕГО набора одним вызовом
│   ├── test_qa.py             ← 10 вопросов (RU/EN чекер)
│   ├── test_speed.py          ← PP/TG на коротком промпте
│   ├── test_longctx.py        ← PP/TG на длинном промпте (факт. контекст)
│   ├── test_cache.py          ← LCP-кеширование KV (агентский паттерн)
│   ├── test_tools.py          ← tool-calls (триггер/цикл/мультишаг)
│   ├── test_vision.py         ← OCR/vision через mmproj (data-URL)
│   ├── ctx_ladder.sh          ← лесенка контекстов: старт + VRAM
│   ├── start_tq3.bat          ← запуск сервера (пример конфига)
│   └── legacy/                ← старые конфиги запуска (июль 2026, справочно)
├── runtime-tq3/               ← рантайм TurboQuant: build/ (CUDA 13.2), build-cu12/ (CUDA 12.8)
├── benchmark/                 ← старая панель бенчмарков (июль 2026, справочно)
└── downloads/                 ← установщики CUDA, логи тестов (временное)
```

## Как добавить новую модель

1. Скачать GGUF в `D:\LMStudio\models\<author>\...` (или рядом).
2. Определить нужный рантайм: обычный llama.cpp / ik_llama.cpp / turbo-tan (см. RIG.md §Форки).
3. Запустить сервер (шаблон конфига в `start_tq3.bat`, флаги из карточки модели).
4. `bash scripts/run_battery.sh http://127.0.0.1:8095 <имя>` — базовый набор.
5. Если нужен большой контекст: лесенка + longctx + сравнение KV-типов (см. METHODOLOGY.md шаги 6–7).
6. Заполнить отчёт по шаблону → `docs/RESULTS/YYYY-MM-DD_<model>.md`.
7. Дописать выводы в `docs/FINDINGS.md`.

## Ключевые конфиги (актуальные на 2026-08-20)

| Модель | Рантайм | Конфиг | TG (короткий) | TG (123k) |
|---|---|---|---|---|
| **Qwen3.6-35B-A3B-MTP UD-Q2_K_XL** ⭐ | mainline (CUDA 12.8) | `-c 131072 -ctk q4_0 -ctv q4_0 -fa on --spec-type draft-mtp --spec-draft-n-max 3 --alias local` | **115 t/s** | **74.0 t/s** |
| Qwen3.6-35B-A3B-MTP-TQ3_4S (резерв) | turbo-tan форк (CUDA 12.8) | `-c 131072 -ctk q8_0 -ctv q8_0 -fa on --spec-type draft-mtp --spec-draft-n-max 2 --alias local` | 109 t/s | 52.7 t/s |

Сервер: `http://127.0.0.1:8095/v1`, alias `local`. Обоснование смены стека: A1–A5 (документация `docs/RESULTS/`).
