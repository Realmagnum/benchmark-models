# Комплексная задача C20: HyperQwen & Context-Lookup Speculative Inference на RTX 4060 Ti 16 GB

> **Статус:** planned / backlog  
> **Дата плана:** 2026-10-05  
> **Приоритет:** высокий  
> **Контур:** `srv-test` (Intel Core i5-12500, 64 GB RAM, NVIDIA GeForce RTX 4060 Ti 16 GB, Ada Lovelace sm_89, Windows 11 25H2 + WSL2 Ubuntu 24.04)  
> **Основа исследования:** проект `syv-ai/HyperQwen` (vLLM + W4A16/Marlin + DFlash2 + Prompt Lookup Drafting + requantized embeddings + FP16 DeltaNet state)  
> **Изоляция:** Production-порты (включая `:8089`) и активные сервисы не трогать. Тестовые порты: `:18020` (vLLM/HyperQwen) и `:18110` (llama-server fallback).

---

## 1. Цель и архитектурная гипотеза

### 1.1. Контекст первоисточника
В экспериментах проекта **HyperQwen** модель **Qwen3.8-27B** на RTX 3090 (24 GB) была разогнана:
- со стоковых **46 ток/с** (чистый физический лимит памяти при W4A16);
- до **121.8 – 127 ток/с** в обычном диалоге/генерации за счет блочного диффузионного драфтера **DFlash 2** и калиброванного 40k draft vocab;
- и до **370 – 381 ток/с** на задачах кодинга, администрирования и рефакторинга за счет **Prompt Lookup Drafting** (`patches/dflash2-lookup-drafting.patch`), когда повторяющиеся n-граммы из промпта драфтятся бесплатно, а окно верификации расширяется до 15–16 токенов за шаг.

### 1.2. Вызов и адаптация под RTX 4060 Ti 16 GB
| Параметр | RTX 3090 (референс) | RTX 4060 Ti 16 GB (`srv-test`) | Вывод для архитектуры |
|---|---|---|---|
| **VRAM** | 24 GB GDDR6X | 16 GB GDDR6 (~15.5 GB доступно с OS) | W4A16 (17.5 GB) не влезает без реквантования эмбеддингов в Int8 (-2.6 GB -> ~15.0 GB) |
| **Шина памяти** | 936 ГБ/с (384-bit) | 288 ГБ/с (128-bit) | Baseline decode медленнее (~18-24 т/с), поэтому выигрыш от спекуляции критичнее |
| **Тензорные ядра** | Gen 3 (Ampere, FP16/INT8) | **Gen 4 (Ada Lovelace, sm_89, нативный FP8 E4M3/E5M2)** | Огромное преимущество Ada: аппаратный FP8 для KV и prefill, быстрый W4A8 Marlin |
| **L2 Cache** | 6 MB | **32 MB** | Существенно ускоряет короткие lookup-проверки и KV-доступ |

**Главная практическая цель:** Выжать максимум из связки **DFlash 2 + Context Lookup Drafting** на RTX 4060 Ti 16 GB, получив:
1. Стабильный запуск 27B-класса (Qwen3.8-27B или гибрида Qwen3.6-35B-A3B) в пределах 15.5 GB VRAM.
2. Скорость **50–70+ т/с** на чистой свободной генерации (против 18-20 т/с baseline).
3. Скорость **150–250+ т/с** на задачах кодинга, правок кода и администрирования конфигураций при задействовании Prompt Lookup.

---

## 2. Матрица сравниваемых конфигураций (A/B)

| Конфигурация | Рантайм | Модель / Веса | Механизм ускорения | Целевой контекст |
|---|---|---|---|---|
| **M0 (Control)** | vLLM / llama-server | Qwen3.8-27B / Qwen3.6-35B W4A16/Q3 | Без спекуляции (baseline) | 8k, 32k, 64k |
| **M1 (HyperQwen Single)** | vLLM (patched) WSL2 | Qwen3.8-27B W4A16 + Int8 heads | DFlash 2 (`k=15`, draft vocab 40k) | 32k – 64k (FP8 KV) |
| **M2 (HyperQwen Lookup)** | vLLM (patched) WSL2 | Qwen3.8-27B W4A16 + Int8 heads | **DFlash 2 + Lookup Drafter (`DFLASH_TOKENS=15`)** | 32k – 64k (FP8 KV) |
| **M3 (Llama-Native Fast)**| llama.cpp (b10850+) Windows | Qwen3.8-27B Mirai S / Q3_K_XL | DFlash n4 + `-np 4..15` (Prompt Lookup) | 64k – 131k (q4_0 KV) |

---

## 3. Детальный пошаговый план реализации

### Фаза 0: Диагностика, санитария памяти и изоляция хоста `srv-test`
**Цель:** Подготовить чистую среду, зафиксировать состояние системы и изолировать production.

1. **Проверка состояния GPU и освобождение VRAM:**
   - На `srv-test` в обычном режиме работает DWM и фоновые процессы.
   - Выполнить проверку и остановить тестовые инстансы `llama-server.exe` (PID 30656) или LM Studio:
     ```powershell
     Stop-Process -Id 30656 -Force -ErrorAction SilentlyContinue
     nvidia-smi --query-gpu=memory.total,memory.used,memory.free --format=csv
     ```
   - Зафиксировать baseline свободной VRAM (должно быть $\ge 15\,400$ MiB).
2. **Проверка готовности WSL2 и Docker:**
   - Проверить статус WSL2 Ubuntu 24.04:
     ```powershell
     wsl -d Ubuntu -e uname -a
     wsl -d Ubuntu -e nvidia-smi
     ```
   - Убедиться в доступности `nvidia-container-toolkit` внутри WSL2.
3. **Изоляция сетевых портов:**
   - Тестовый стек HyperQwen привязывается к порту `:18020`.
   - Native llama-server стек привязывается к порту `:18110`.
   - Production `:8089` строго изолирован.

---

### Фаза 1: Развёртывание стека HyperQwen (WSL2 / vLLM Track)
**Цель:** Собрать и адаптировать оптимизированный рантайм HyperQwen под архитектуру Ada Lovelace (sm_89) и 16 GB VRAM.

1. **Клонирование репозитория в рабочую область:**
   - Внутри WSL2 (на диске `/mnt/d/!Projects/` или в home WSL2):
     ```bash
     cd /mnt/d/!Projects
     git clone https://github.com/syv-ai/HyperQwen.git hyperqwen
     cd hyperqwen
     ```
2. **Аудит и применение патчей:**
   - `patches/qwen3_5-embed-quant.patch` — dequant-on-gather для Int8 embedding matrices.
   - `patches/marlin-int8-negative-scales.patch` — исправление знака AutoRound W4A8 для Marlin.
   - `patches/dflash2-lookup-drafting.patch` — ключевой патч драфтинга N-грамм из контекста и динамического блока верификации.
   - `patches/spec-decode-attn.patch` — Split-KV Triton kernel для детекста (FA2 недогружает SM при верификации пачки токенов).
3. **Реквантование весов под 16 GB VRAM:**
   - Запустить pipeline реквантования `prepare/quant_lm_head.py` и `prepare/quant_embed.py`:
     - Сжатие `lm_head` и `embed_tokens` в Int8 group-128 высвобождает **2.6 GB VRAM**, переводя базовый вес 27B модели с ~17.5 GB в безопасные ~14.9–15.1 GB!
   - Построение калиброванного draft vocabulary:
     ```bash
     python3 prepare/build_draft_vocab.py --model Qwen/Qwen3.8-27B --output prepare/draft_vocab_ids.json
     ```
4. **Конфигурация `.env` для RTX 4060 Ti 16 GB:**
   ```env
   PROFILE=single
   SPEC=dflash2
   LOOKUP=1
   DFLASH_TOKENS=15
   GPU_UTIL=0.94
   MAX_MODEL_LEN=32768
   KV_CACHE_DTYPE=fp8
   INT8_ACT=int8
   VLLM_WSL2_ENABLE_PIN_MEMORY=1
   PORT=18020
   ```
   *Параметры `INT8_ACT=int8` и `KV_CACHE_DTYPE=fp8` активируют аппаратные тензорные ядра Ada Lovelace 4060 Ti, разгружая пропускную способность памяти.*

---

### Фаза 2: Native Windows llama.cpp Track (Baseline & Fallback)
**Цель:** Создать параллельный нативный контур без WSL2-оверхеда на базе свежего `llama.cpp` (b10850+).

1. **Подготовка артефактов:**
   - Target: `Qwen3.8-27B-S-mirai.gguf` или `Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf` (из каталога `D:\LMStudio\models`).
   - Drafter: `incoai/Qwen3.8-27B-DFlash2` (или скомпилированный Q8_0 GGUF драфтера DFlash).
2. **Параметры запуска нативного сервера на `:18110`:**
   ```powershell
   .\llama-server.exe `
     -m "D:\LMStudio\models\Qwen3.8-27B-S-mirai.gguf" `
     --model-draft "D:\LMStudio\models\incoai\Qwen3.8-27B-DFlash2.gguf" `
     --spec-type draft-dflash `
     --spec-draft-n-max 4 `
     --lookup `
     -c 65536 `
     -ctk q4_0 -ctv q4_0 `
     -fa on `
     --port 18110 `
     -np 1
   ```

---

### Фаза 3: Протокол бенчмаркинга и замеры производительности
**Цель:** Достоверно измерить вклад каждого компонента в ускорение на задачах разного профиля.

1. **Батарея тестов по типам нагрузки:**
   - **Тест A (Free Reasoning / Creative):** Промпт без пересечений с ответом (рассуждение, математика, логика). Замеряется чистая работа DFlash 2 драфтера.
   - **Тест B (Code Refactoring & Quoting):** Промпт содержит 200–500 строк кода. Запрос требует переписать или модифицировать класс/функцию. Замеряется активация Prompt Lookup Drafter (`DFLASH_TOKENS=15`).
   - **Тест C (Config / Admin Editing):** Правка сложных YAML/JSON конфигураций (типичные задачи DevOps для srv-test).
2. **Лесенка контекста:**
   - 4k -> 16k -> 32k -> 64k токенов.
   - Фиксация: TTFT (ms), Tokens/sec (TG), VRAM Peak (MiB), Draft Acceptance Rate (%).
3. **Критерии успеха производительности:**
   - TG в Тесте A (свободная генерация) $\ge 45$ ток/с (против $\sim 18$ ток/с baseline).
   - TG в Тесте B (код/рефакторинг с lookup) $\ge 150$ ток/с (пики до 250+ ток/с).
   - Стабильное потребление VRAM $< 15.6$ GB без OOM и сброса страниц в системную RAM.

---

### Фаза 4: Верификация качества и валидация
**Цель:** Доказать, что ускорение через квантование эмбеддингов и lookup-спекуляцию является абсолютно точным (lossless).

1. **Needle In A Haystack (NIAH):**
   - 4 глубины (25%, 50%, 75%, 100%) на глубине 32k и 64k. Критерий: 4/4 PASS.
2. **LiveCodeBench Lite 50:**
   - Прогон 50 тестовых задач по кодингу. Проверка соответствия pass@1 baseline-модели.
3. **Проверка стабильности спекулятивных цепочек:**
   - Отсутствие артефактов повторов (repetition loops) при высоком `DFLASH_TOKENS`.
   - Контроль корректности sampling (greedy vs default temp 0.6).

---

### Фаза 5: Интеграция в агентскую среду и отчетность
1. Сохранение отчета замеров в `docs/RESULTS/YYYY-MM-DD_c20-hyperqwen-4060ti.md`.
2. Обновление сводной таблицы в `docs/TASKS.md` и `FINDINGS.md`.
3. При подтверждении превосходства стека — формирование конфигурационного профиля для подключения локального агента Hermes (`srv-test\admin`) к `:18020`.
