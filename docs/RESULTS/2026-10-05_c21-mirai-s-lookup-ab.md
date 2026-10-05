# Отчёт C21: Mirai S Qwen3.8-27B — A/B матрица Baseline vs Native MTP vs Prompt Lookup на RTX 4060 Ti 16 GB

> **Дата проведения:** 2026-10-05  
> **Контур:** `srv-test` (Intel Core i5-12500, 64 GB RAM, NVIDIA GeForce RTX 4060 Ti 16 GB, Ada Lovelace sm_89, драйвер 610.88, CUDA 13.3)  
> **ОС:** Windows 11 25H2  
> **Модель:** `D:\LMStudio\models\alesha-pro\Qwen3.8-27B-S-mirai-GGUF\Qwen3.8-27B-S-mirai.gguf` (2.4-bit QTIP trellis, 10.4 GB)  
> **Рантайм:** `D:\!Projects\benchmark-models\runtime-mirai\build-cu12\bin\Release\llama-server.exe`  
> **Скрипт эксперимента:** `scripts/c21_mirai_ab_full.py`, сырые данные: `scripts/c21_mirai_full_results.json`  

---

## 1. Сводная таблица результатов

Все замеры выполнены на одинаковом контексте 16k, `-np 1`, `KV q4_0`, greedy-сэмплинг (`temperature=0.0`), на идентичных задачах:
- **Task 1 (Free Logic):** Генерация потокобезопасного кэша с TTL с нуля (тест нейросетевого драфта из весов).
- **Task 2 (Refactoring / Quoting):** Рефакторинг и расширение пула соединений с сохранением определений, методов и переменных из промпта (тест Prompt Lookup механизма).

| Конфигурация | Аргументы спекуляции | Task 1: Free Logic (TG) | Task 2: Code Refactor (TG) | Prefill (Task 2) | Прирост к Baseline (T1 / T2) |
|---|---|:---:|:---:|:---:|:---:|
| **M0: Baseline** | `--spec-type none` | **25.07 tok/s** | **25.03 tok/s** | 531.82 tok/s | 1.00× / 1.00× (база) |
| **M1: Native MTP n3** | `--spec-type draft-mtp --spec-draft-n-max 3` | **54.50 tok/s** | **64.15 tok/s** | 492.41 tok/s | **2.17×** / **2.56×** |
| **M2: Prompt Lookup** | `--spec-type ngram-simple -n 4 -m 24` | **24.78 tok/s** | **191.20 tok/s** | 532.70 tok/s | 0.99× / **7.64×** 🚀 |
| **M3: Combo (MTP + Lookup)** | `--spec-type draft-mtp,ngram-simple --spec-draft-n-max 3 -n 4 -m 24` | **51.58 tok/s** | **186.17 tok/s** | 492.27 tok/s | **2.06×** / **7.44×** ⭐ |
| **M4: Combo Aggressive** | `--spec-type draft-mtp,ngram-simple --spec-draft-n-max 4 -n 4 -m 32` | **47.99 tok/s** | **174.74 tok/s** | 493.95 tok/s | 1.91× / 6.98× |

---

## 2. Ключевые выводы

1. **Эмпирическое подтверждение природы «370 т/с»:**
   - В исследовании HyperQwen разгон до 370–381 т/с на RTX 3090 был зафиксирован именно на задачах рефакторинга/цитирования за счёт Prompt Lookup Drafting.
   - На потребительской карте RTX 4060 Ti 16 GB включение Prompt Lookup (`--spec-type ngram-simple`) показало аналогичный взрывной рост: с **25.03 tok/s** до **191.20 tok/s** (ускорение в **7.64 раза**).
   
2. **Преимущество гибрида (Combo M3):**
   - Режим **M2 (только Lookup)** ускоряет исключительно совпадения с контекстом, оставаясь на уровне 24.78 tok/s при генерации нового кода.
   - Режим **M3 (`draft-mtp,ngram-simple`)** является **универсальным оптимумом для агентов и DevOps**:
     - он удваивает скорость на новом коде/рассуждениях (**51.58 tok/s**);
     - и ускоряет в 7.4 раза задачи рефакторинга/правок конфигураций (**186.17 tok/s**).

3. **Память и VRAM:**
   - Модель Mirai S (10.4 GB) вместе с KV-кэшем 16k и таблицами MTP/Lookup стабильно потребляет **~10.4–10.9 ГБ VRAM**, оставляя более 5 ГБ запаса на RTX 4060 Ti.
   - Ни в одном из режимов не произошло выхода за пределы VRAM или деградации текста.

4. **Рекомендуемая production-конфигурация запуска Mirai S на `srv-test`:**
   ```powershell
   llama-server.exe `
     -m "D:\LMStudio\models\alesha-pro\Qwen3.8-27B-S-mirai-GGUF\Qwen3.8-27B-S-mirai.gguf" `
     --host 127.0.0.1 --port 8110 `
     --alias Mirai-S --jinja `
     -c 65536 -np 1 `
     -ctk q4_0 -ctv q4_0 -fa on `
     --spec-type draft-mtp,ngram-simple `
     --spec-draft-n-max 3 `
     --spec-ngram-simple-size-n 4 `
     --spec-ngram-simple-size-m 24 `
     -b 1024 -ub 512 `
     -ngl 99 --fit off
   ```
