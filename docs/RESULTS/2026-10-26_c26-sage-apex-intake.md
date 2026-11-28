# C26: Sage APEX-I MiniPlus V2.1 — проверка на RTX 4060 Ti

2026-10-26. Первичная интеграция и текстовые проверки завершены; полный исследовательский план C26 остаётся running.

Принят [план](../TASKS-SAGE-A1.5-APEX-MINIPLUS.md) из Gitea realmagnum/benchmark-models, ветка sage-a15-apex-miniplus, head b69785661b32e1ad92a37605619a979c7dd1682d. История и удаления устаревшей ветки не переносились; commit/push не выполнялись.

## Артефакт и параметры

- i5-12500, RTX 4060 Ti 16 GB, 64 GB RAM, driver 610.88; clocks не фиксировались. Прогнозы для 5070 Ti/128 GB не считаются измерениями.
- HF IsValorum/Sage-A1.5-APEX-I-MiniPlus-V2.1-GGUF, revision d7a48aec858865a85b31f7d6848a134d1abdebec.
- GGUF 15,230,815,712 bytes, SHA256 проверен: 70af13c8e8914d79fe217b68f40879a07dfe8c2a1cb88e6d0de13af17f329842. Путь D:\AI\models\sage-a15-apex-miniplus\Sage-A1.5.APEX-I-MiniPlus-V2.1.gguf.
- Mmproj 899,282,880 bytes проверен, но vision в этих измерениях выключен.
- llama.cpp b11887 / 6050b467c, CUDA 12 runtime; Q4_0 KV, один слот, fit on / target 768 MiB, MTP draft n2 либо none. Fit использует CPU tensor overrides; full-GPU размещение не заявляется.
- Wrapper: D:\!Projects\llama-swap\profiles\run-sage-apex.ps1. В живой config добавлены 8 экспериментальных вариантов: baseline/MTP2 × 8K/32K/64K/128K. Технический ID: sage-a1.5-llama.cpp*mtp2-1slot-apex-miniplus*32k; alias sage-apex. Активный assistant profile и startup qns-s-long-256k сохранены.

## Скорость

Три повтора, 512 новых output tokens, seed 42 / temperature 0, cache_prompt=false и cache_n=0. Порядок baseline/MTP чередуется между раундами; короткий/длинный вход идут последовательно. Задача одинакова, служебные nonce различаются по раунду/режиму; это не побитовое сравнение одинакового prompt. Медианы и диапазон TG:

| Режим | Вход, токены | PP, ток/с | TG, ток/с (min–max) |
|---|---:|---:|---:|
| nospec | 496 | 1383.5 | 85.4 (85.3–85.5) |
| nospec | 31546 | 2852.9 | 67.8 (67.8–67.8) |
| mtp2 | 496 | 1063.6 | 101.9 (96.9–105.3) |
| mtp2 | 31546 | 2432.4 | 79.3 (79.0–80.9) |

Loader входит в end-to-end первого запроса и не входит в engine PP/TG. MTP улучшает decode, но его prefill может быть медленнее baseline: оценивать также полное время задачи.

Отдельная лесенка MTP2, один прогон / 256 output tokens:

| Allocation | Фактический вход | PP | TG |
|---|---:|---:|---:|
| 32K | 31,560 | 2409.7 | 78.3 |
| 64K | 59,460 | 1944.7 | 61.9 |
| 128K | 119,940 | 1357.8 | 45.6 |

Каждый SSE завершён [DONE]; ключ из начала входа найден. Отдельный трёхключевой тест на 119,965 токенах вернул точный JSON с ALPHA/BETA/GAMMA из начала/середины/конца; PP 1336.5, TG 45.4, cache_n=0. Это синтетическое retrieval, не доказательство качества сложного анализа 120K. Allocation 128K не равен полностью проверенным 131072 токенам.

## Качество и ограничения

Базовый integration smoke 5/5 (арифметика/RU/JSON/tool/roundtrip). Повторно использован фиксированный [локальный quality smoke](../../scripts/mirai_validation_quality.py), включая исполнение сгенерированных функций с граничными случаями, schema и выбор инструментов:

mtp2: 10/13, errors=0; nospec: 10/13, errors=0.

В обоих режимах одинаковые ошибки: 137*29-418 → 3553 вместо 3555; (-43)*17+208 → -521 вместо -523; merge_ranges ошибочно объединяет соседние целые интервалы с разницей 1, хотя требовалось совпадение концов. Thinking выключен; результаты не характеризуют режим с reasoning.

Это ограниченная проверка корректности, не LiveCodeBench и не полный coding/agent benchmark. Не проверены: vision, нагрузка/параллельные клиенты, длительная стабильность, научные suites, общий reasoning на длинном контексте. Другой Sage IQ3_S не считается тем же артефактом. DFlash2/DSpark не включены: совместимость/VRAM требуют отдельных гейтов.

На входе 31.5K сумма engine PP+TG составляет около 18.60 s baseline и 19.42 s MTP2: выигрыш decode не компенсирует более медленный prefill при 512 output tokens. На коротком входе MTP2 decode быстрее примерно на 19%; на 31.5K — на 17%. Не включать loader в эти суммы.

Практически: 32K MTP2 — кандидат для быстрого текста/tools; 64K/128K доступны для дальнейших тестов длинных задач с заметным снижением скорости. Автоматически заменять рабочий QNS по этим данным оснований нет.

## Воспроизводимость

[Manifest](../../experiments/C26/manifest.yaml), [SSE runner](../../experiments/C26/probe.py), [повторы](../../experiments/C26/repeat.ps1), [downloader](../../experiments/C26/download.py). Raw evidence: D:\AI\evidence\benchmark-models\C26\20261026; SSE, timing JSON, quality request/response/checks сохранены. Конфиги и профили до изменения сохранены в D:\!Projects\llama-swap\backups\runtime-upgrade-20261025. Показания nvidia-smi во время long run: около 15.2–15.3 GiB занято, 0.8–0.9 GiB свободно; это снимки, не инструментально подтверждённый peak.
