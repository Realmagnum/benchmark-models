# TASKS — очередь проверок, гипотез и моделей

> Статус трекера на 2026-09-29: **C13, C14, A9, A10, A11, A12, B18 выполнены** (см. ниже). Новые задачи: **C15, C16, C17** (Qwen3.6-35B-A3B тяжёлые кванты) и **C18** (DFlash2 vs DFlash на Q3). Внешние зависимости: A7, B3, C2, C4. Мониторинг: E.
> Полные результаты — в `RESULTS/`, выводы — в `FINDINGS.md`, журнал — в `LOG-autonomous.md`. Новая задача C18 и рабочие заметки — `DFLASH2.md`.

## Глобальные ограничения (пользователь, 2026-08-28)

- Остаёмся на CUDA 12.х (не 13.2).
- У пользователя **одна GPU** — 2×GPU/B6 не применяется.
- **Dense-модели >20B параметров НЕ тестируем** (потолок ~18–25 t/s, см. C1/C10).
- **512k + 2 потока** — только на Q2_K_XL или более мелких моделях.

## Легенда категорий

| Буква | Назначение | Результат идёт в |
|---|---|---|
| **A** | Влияет на **текущий стек** (рантайм/квант/KV/параметры по умолчанию) | FINDINGS.md + обновление стека |
| **B** | Расширение **арсенала** режимов запуска (ncmoe, fit, sweep'ы) | RESULTS/ + рекомендация в FINDINGS.md |
| **C** | **Конкретные модели** для прогона на 16 ГБ | RESULTS/ + сводная таблица |
| **D** | **Методики/инструменты** замера (как измеряем) | scripts/ + METHODOLOGY.md |
| **E** | **Мониторинг** внешних событий | при событии → превращается в A/B/C |

## Открытые задачи

**Кандидат для разбора — Strata sampling/seed и сравнение Flash-Next с Mirai.** Статус: intake, не готовый и не запущенный эксперимент; не меняет текущие приоритеты. Гипотезы, границы и матрица проверки: [файл-кандидат](TASKS-STRATA-SEED-CANDIDATE.md). После разбора назначить ID и оформить manifest по действующему workflow.

**Mirai S: цикл проверки 2026-10-13 завершён.** [Протокол](TASKS-MIRAI-VALIDATION-2026-10-13.md), [аудит и результаты](RESULTS/2026-10-13_mirai-s-audit-and-validation.md). Ёмкость retrieval: 17/17 PASS до250000 в каждом из двух одновременно поданных запросов; без OOM/усечения. Два250k очень медленны: последний ответ через41.6мин. Sustained decode двух полностью заполненных busy-слотов ещё не проверен. Контроли none/MTPn3/hybridn4 завершены, короткое качество12/13 во всех режимах; greedy output parity частичная. Тестовые серверы остановлены. C19/Bonsai, большие suites, cache/interleaving и законченный код остаются открытыми; старые C21/C22 цифры ограничены короткими workloads и копированием промпта.


### Бэклог — сравнение практических стеков (добавлено 2026-10-05)

**C22 ✅ — Mirai-S Context-Ladder: масштабирование MTP + Prompt Lookup на ступенях 32k, 64k, 128k, 170k на RTX 4060 Ti 16 GB**

**Вердикт:** Экспериментально подтверждена высокая эффективность связки Combo (MTP n3 + Prompt Lookup n4 m24) на глубоких контекстах до 170k. На задачах рефакторинга/кодинга acceptance rate драфта держится стабильно на уровне **87.0%**, обеспечивая скорость **159.8 tok/s** (32k), **135.9 tok/s** (64k), **103.8 tok/s** (128k) и **91.1 tok/s** (170k) — даже на пределе контекста генерация в 3.6× быстрее бейзлайна без спекуляции. На свободной логике (MTP) скорость масштабируется 34.4 → 25.4 → 19.4 → 18.2 tok/s. Потребление VRAM зафиксировано на уровне 15.05 GB без OOM. Отчёт: `docs/RESULTS/2026-10-06_c22-mirai-s-context-ladder.md`.

**C21 ✅ — Mirai S Qwen3.8-27B: Baseline vs Native MTP vs Prompt-Lookup vs MTP+Lookup на RTX 4060 Ti 16 GB**

**Вердикт:** Экспериментально подтверждена природа феномена «370 т/с» на RTX 4060 Ti. Baseline без спекуляции выдаёт **25.07 tok/s**. Включение Prompt Lookup (`--spec-type ngram-simple -n 4 -m 24`) на задачах рефакторинга/цитирования контекста разгоняет генерацию до **191.20 tok/s (7.64× ускорение)**. Комбинированный режим Combo (`--spec-type draft-mtp,ngram-simple`) даёт универсальное ускорение: **51.58 tok/s (2.06×)** на новом коде/логике и **186.17 tok/s (7.44×)** на рефакторинге/кодинге с контекстом при расходе VRAM ~10.5 ГБ. Отчёт: `docs/RESULTS/2026-10-05_c21-mirai-s-lookup-ab.md`.



**C19 — Mirai S + MTP n3 vs Qwen3.6-35B-A3B Q2_K_XL + DFlash n4**

**Статус:** backlog / planned. **Приоритет:** высокий. Постановка по прямому запросу пользователя; Mirai S 27B — исключение для этой задачи из общего ограничения на dense-модели >20B.

**План:** [TASKS-MIRAI-MTP-QWEN-DFLASH-AB.md](TASKS-MIRAI-MTP-QWEN-DFLASH-AB.md).

**Что делать:**
1. На RTX 4060 Ti 16 GB сравнить Mirai S Qwen3.8-27B + native MTP n3 и Qwen3.6-35B-A3B UD-Q2_K_XL + DFlash n4; закрепить artifacts, runtime commits и общий harness.
2. Выполнить контрольные прогоны обеих моделей без speculation; измерить вклад ускорения внутри каждого стека.
3. Проверить реальные контексты 64k / 128k / 150k / 180k / 200k / 250k до подтверждённого предела каждой стороны; отдельно оценить общий стабильный контекст и индивидуальную ёмкость.
4. Прогнать LiveCodeBench Lite 50, BFCL subset, MATH-500, IFEval и AppWorld 50 на одинаковых manifests; для AppWorld — pass@1 и три независимые попытки.
5. Сопоставить качество, long-context speed, TTFT, wall time до успеха, VRAM/RAM и failures; результат оформить с uncertainty и paired task outcomes.

**Критерий завершения:** проверены ускоренные и контрольные режимы, выполнены context/performance matrix и все пять quality suites; raw evidence и воспроизводимый отчёт сохранены. Недоступные этапы означают partial/blocked report. Production и активные серверы не трогать; тестовый порт — свободный изолированный, предпочтительно `:18110`.

**Артефакт:** `docs/RESULTS/YYYY-MM-DD_mirai-mtp-vs-qwen-q2-dflash-ab.md`.

### Новые и готовые к запуску (2026-09-08)

Эти задачи появились из проверки свежих версий рантаймов: mainline с 17.08 вырос на 381 коммит, ik_llama — на 36, turbo-tan — на 23. Ниже каждая задача расписана: зачем, что делать, как поймём результат.

---

**A9 ✅ — Перейти ли на свежий mainline?**
**Вердикт:** переход оправдан. Билд `458681e` (CUDA 12.8) против `50f068f`: **+6.7% TG на 64k** (74.41 vs 69.76), **+0.5% на 262k** (75.14 vs 74.79), оба стабильны на 262k с MTP. Основной бонус — исправленная стабильность длинного контекста относительно старого `34af94c`; старые бинарники пока сохраняем. Отчёт: `RESULTS/2026-09-08_a9-mainline-ab.md`.

**A10 ✅ — Новый DFlash2 быстрее MTP**
**Вердикт:** DFlash n4 на Qwen3.6-35B-A3B: **145.15 t/s @64k** против MTP n3 **73.40 t/s** (1.98x), baseline 85.90 t/s (1.69x). На 262k DFlash n4 стабилен: **122.03 t/s**, 6/6 запросов, VRAM 15.94 ГБ. n8=126.25, n15=103.12 — хуже из-за падения acceptance. Рабочий режим: mainline `458681e`, `--spec-type draft-dflash`, `--spec-draft-n-max 4`, `-np 1`, KV q4_0. `abhinand`-GGUF несовместим по metadata; применён исправленный `williamliao`-GGUF. Отчёт: `RESULTS/2026-09-08_a10-dflash-vs-mtp.md`. Закрывает B5.

**B18 ✅ — Полезен ли новый ik_llama? (Windows: эффекта нет)**
**Вердикт:** свежий `fe215a8` (version 374) против `8337e4c` дал 18.39 против 18.35 t/s (+0.2%, погрешность) на native IQ4_KS. `--defer-ple` отсутствует в старом билде и на новом (Linux-only по help) не изменил результат: 18.39 t/s и ~15.3 ГБ VRAM. CUDA graphs уже включены; отдельного выигрыша не выявлено. Отчёт: `RESULTS/2026-09-08_b18-ik-defer-ple.md`.

---

### Новые кандидаты — очередь C (добавлено 2026-09-26)

Три варианта Qwen3.6-35B-A3B в «тяжёлых» квантах для оценки компромисса качество/контекст/скорость.
**Приоритет:** максимальный реальный контекст → скорость → качество ≥ UD-Q3_K_M/Q3_K_XL.  
**Протокол:** A12-методология (DFlash n4 как основной спекулятивный режим) + C14-лесенка реального контекста (labirint.txt) + LiveCodeBench Lite 50 задач.  
**Baseline-планка:** A12 (Q3_K_XL DFlash n4): 74.28 t/s @64k; NIAH 4/4 до 245k.  

---

**C15 ✅ — `SC117/Qwen3.6-35B-A3B-uncensored-heretic-Native-MTP-Preserved-APEX-GGUF` (APEX-I-Compact, ~17 GB)**

Цель: проверить, не деградирует ли качество heretic-abliteration + APEX-квантования относительно стандартного unsloth UD-Q3_K_M.

**Что делать:**
1. Скачать APEX-I-Compact (~17–18 GB) или APEX-I-Balanced (~21.9 GB) из HF.  
2. Выяснить рабочий вариант DFlash под эти веса: проверить `williamliao` Q8_0 DFlash-голову (она обучена на vanilla Qwen3.6-35B-A3B, совместимость — главный вопрос).  
3. Запустить: `--fit on --fit-ctx <CTX> -c <CTX> -ctk q4_0 -ctv q4_0 -fa on -np 1 -t 12`, locked 2800 MHz.  
4. **Лесенка реального контекста** (A12/C14-стиль): labirint.txt, 64k / 131k / 196k / 245k / 260k.  
5. **DFlash n4 sweep @64k и @131k**: средний TG, VRAM, acceptance.  
6. **LiveCodeBench Lite 50 задач** (скрипт `bonsai_livecodebench_n1.py` — адаптировать).  
7. Сравнить с A11 (UD-Q2_K_XL DFlash 4/4 NIAH) и A12 (Q3_K_XL DFlash 74.3 t/s).  

**Критерий «прошёл»:** NIAH PASS до ≥196k; LiveCodeBench ≥50% (ориг. Q3_K_XL/MTP не тестировался на LCB — Bonsai C14 даёт ориентир 70%); TG ≥40 t/s @64k с DFlash.  
**Артефакты:** `scripts/c15_apex_mtp_bench.py`, `docs/RESULTS/2026-xx-xx_c15-sc117-apex-mtp.md`.

**Вердикт (2026-09-30):** native MTP n3 — практический режим: exact retrieval PASS до **251,813** реальных токенов и **43/50 (86%)** LiveCodeBench Lite. DFlash n4 также стабилен до 251,813, но уступает на всех ключевых long-context глубинах и не проходит формальный speed-порог C15: 29.58 t/s @64k против требуемых ≥40. C15 закрыта как отрицательный результат для DFlash-скорости, но положительный для long context и качества. Отчёт: `docs/RESULTS/2026-09-30_c15-sc117-apex-mtp.md`.

---

**C16 ✅ — `localweights/Qwen3.6-35B-A3B-MTP-IQ4_XS-Q8nextn-GGUF` (~19.4 GB)**

Цель: проверить, даёт ли изолированная Q8_0 MTP-голова (nextn) заметно более высокий acceptance rate и/или качество vs DFlash Q8_0. Размер меньше SC117 → больше VRAM под KV-кэш.

**Что делать:**
1. Скачать GGUF-файл из HF (`localweights/Qwen3.6-35B-A3B-MTP-IQ4_XS-Q8nextn-GGUF`).  
2. **A: Нативный MTP** (`--spec-type draft-mtp`, nextn-слои встроены): sweep n-max 2..5 @64k.  
3. **B: DFlash** (`williamliao` Q8_0 драфт): DFlash n4 @64k, сравнить с нативным MTP.  
4. **Лесенка контекста** (C14-стиль, labirint.txt): 64k / 131k / 196k / 245k с обоими режимами.  
5. **LiveCodeBench Lite 50 задач** в лучшем по TG режиме.  
6. VRAM-профиль: IQ4_XS меньше — проверить, освободившийся VRAM реально уходит под KV (ожидание: +1–2 ГБ под KV на 262k).  

**Критерий «прошёл»:** NIAH PASS до ≥196k; нативный MTP TG ≥50 t/s @64k (иначе DFlash обязателен); LiveCodeBench ≥50%.  
**Артефакты:** `scripts/c16_iq4xs_q8nextn_bench.py`, `docs/RESULTS/2026-xx-xx_c16-localweights-iq4xs.md`.

**Вердикт (2026-09-29):** native MTP n3 — лучший режим: 73.28 t/s @64k; DFlash n4 совместим, но медленнее (50.29 t/s). Оба режима проходят retrieval до 246,622 реальных токенов; DFlash набрал 43/50 (86%) в LiveCodeBench Lite. Отчёт: `docs/RESULTS/2026-09-29_c16-localweights-iq4xs.md`.

---

**C17 ⏳ — `varjosoft/Qwen3.6-35B-A3B-TQ-apex3` + конвертация MTP-головы в Q8_0 GGUF (~18.6 GB)**

Цель: верифицировать, запускается ли TurboQuant в llama.cpp mainline на Windows без кастомного рантайма, и если да — сравнить quality (GSM8K-proxy: HumanEval) против UD-Q3_K_XL.

**Что делать:**
1. Проверить наличие готового GGUF-конвертированного варианта TQ-apex3 на HF (поиск по `Qwen3.6-35B-A3B-TQ-apex3 GGUF`).  
2. Если готового нет: конвертировать через `convert_hf_to_gguf.py` из mainline с правилом `blk.40.*.nextn.*=q8_0` для MTP-головы. **Это главная зависимость — без GGUF тест невозможен.** Размер модели на HF ~18.6 ГБ (bf16?) — уточнить формат источника.  
3. При успешной загрузке: лесенка 64k / 131k / 196k / 245k + DFlash n4 sweep.  
4. **HumanEval полный сет** (адаптированный harness с `from typing import *`) — из A11 известно, что Q2_K_XL даёт 9/10; TQ-apex3 должен быть ≥Q3_K_XL.  
5. LiveCodeBench Lite 50 задач.  

**Риски / условия провала:**
- TQ-apex3 — нативный TurboQuant (PyTorch), не GGUF. Требует либо готовой конвертации, либо конвертора. На Windows без WSL2 это может быть трудоёмко.  
- DFlash-голова `williamliao` обучена на vanilla весах — совместимость с TQ-apex3 под вопросом.  
- **Если GGUF-конвертация недоступна → задача переходит в статус «ждёт»** (аналог A7/B3).  

**Критерий «прошёл»:** успешный старт llama-server + NIAH ≥196k; HumanEval ≥7/10; LiveCodeBench ≥60%.
**Артефакты:** `scripts/c17_tqapex3_bench.py`, `docs/RESULTS/2026-xx-xx_c17-tqapex3.md`.

**Статус (2026-09-30): ждёт GGUF-конвертацию.** В локальном хранилище нет ни исходного TQ-apex3, ни готового GGUF. Предварительная проверка mainline-конвертера показала, что для нативного формата `tq3_native` нет входного импортёра; среды конвертации также не содержат требуемых Python-зависимостей. Поэтому запуск, NIAH, HumanEval и LiveCodeBench пока не выполнялись. Детали и условия разблокировки: `docs/RESULTS/2026-09-30_c17-tqapex3-preflight.md`.

---

**C18 ✅ — DFlash2 против DFlash на Qwen3.6-35B-A3B UD-Q3_K_XL**

**Вердикт:** DFlash2 Q8_0 с `n=3` быстрее DFlash n4 на 64k (**70.51 против 65.36 t/s, +7.9%**) и использует примерно на 0.4 ГБ меньше VRAM. Но при выделении 131k контекста он нестабилен и даёт **41.16 против 63.90 t/s (-35.6%)**. Поэтому DFlash n4 остаётся основным режимом для длинного контекста; DFlash2 n3 — только эксперимент для коротких запросов. NIAH/coding/agentic/LCB для DFlash2 не запускались: кандидат не прошёл практический long-context gate. Отчёт: `RESULTS/2026-09-30_c18-dflash2-vs-dflash.md`.

Цель: проверить, повышают ли локальные dynamic convolutions и selector в DFlash2 скорость или acceptance относительно уже проверенного DFlash n4, не ухудшая устойчивость длинного контекста и качество ответов. Это A/B именно между двумя draft-моделями: target, runtime, параметры сервера, запросы и seed должны быть одинаковыми.

**Материалы уже скачаны:**
1. Draft: `D:\LMStudio\models\incoai\Qwen3.6-35B-A3B-DFlash2\model.safetensors`, источник `incoai/Qwen3.6-35B-A3B-DFlash2`, revision `51ef7b6923ad6c14cb1bb41c37a9041446496ab6`.
2. Target: существующий `D:\LMStudio\models\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-MTP-UD-Q3_K_XL.gguf`.
3. Минимальный target-HF каталог для конвертера: `D:\LMStudio\models\Qwen\Qwen3.6-35B-A3B-config` (только config/tokenizer; веса target не скачивать).
4. Для runtime нужна сборка llama.cpp с поддержкой DFlash2; старый `34af94c` не использовать. Подробности и команды — `docs/DFLASH2.md`.

**Что делать:**
1. Пересобрать `runtime-mainline` из `src-llama\llama.cpp` на актуальном исходнике с CUDA 12.8; сохранить точный commit и `llama-server --version`.
2. Конвертировать DFlash2 в отдельный GGUF через `convert_hf_to_gguf.py --target-model-dir ...`; зафиксировать SHA-256, версию конвертера и loader metadata. Если конвертер или loader откажется, сохранить точный текст ошибки и не подменять DFlash2 обычным DFlash.
3. Smoke test: `llama-server` с Q3 target, `--model-draft <DFlash2.gguf>`, `--spec-type draft-dflash`, q4_0 KV, `--fit on --fit-ctx 262144 -c 262144`, `-np 1`; подтвердить один ответ и отсутствие fallback.
4. Сделать sweep `n-max=2..8` на 64k. Для каждого значения сохранить TG, draft acceptance, VRAM, ошибки и повторяемость (≥4 запроса); выбрать максимум по средней TG, а не по одному пику.
5. Честное A/B: DFlash n4 (контроль из A12) против лучшего DFlash2, на 64k и 131k; запускать в перемежающемся порядке после прогрева, с одинаковыми короткими coding/technical prompts, `temperature=0`, `seed=7`, clock lock 2800 MHz.
6. Для победителя и DFlash n4 выполнить NIAH 65k/131k/196k/245k, HumanEval canonical subset, agentic stress и LiveCodeBench Lite 50. Проверить exact retrieval, VRAM и чистое завершение сервера.

**Критерий «прошёл»:** DFlash2 успешно конвертируется и стартует; нет quality/regression в NIAH; средняя TG на 64k не ниже DFlash n4 более чем на 3%, либо прирост ≥5% при сопоставимой acceptance и VRAM. При невыполнении — оставить DFlash n4 основным режимом, а DFlash2 оформить как отрицательный результат.

**Артефакты:** `scripts/c18_dflash2_vs_dflash.py`, `scripts/c18_dflash2_vs_dflash_results.json`, `scripts/c18_dflash2_*.log`, `docs/RESULTS/2026-xx-xx_c18-dflash2-vs-dflash.md`, `docs/DFLASH2.md`.

---

**Порядок выполнения C15–C18:**
`C18 → C16 → C15 → C17` — C18 уже обеспечен материалами и проверяет потенциальную замену текущего DFlash; далее от наиболее готового к наиболее рискованному (C17 зависит от конвертации).
Все три используют общий DFlash-драфт `Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf` как ускоритель.  
Скрипты базируются на `a11_dflash_quant_stress.py` + `bonsai_livecodebench_n1.py`.

---

### Ждут внешних событий (заблокированы)

| # | Задача | Почему ждём | Что делать, когда разблокируется |
|---|---|---|---|
| **A7** | mradermacher i1 vs unsloth UD на русском | не докачан файл модели | прогнать RU-батарею, сравнить с UD |

| **C2** | Qwen3-Coder-30B-A3B-2507 | не скачан | полный прогон батареи |
| **C4** | Qwen3.6-28B-REAP20-A3B | не скачан | проверка, не деградирует ли русский |

### Как сверялись с версиями рантаймов (2026-09-08)

- mainline: у нас b10470 (34af94c, 17.08) → в апстриме уже **b10850** (67672dc, 07.09) — **+381 коммит**.
- ik_llama: у нас 8337e4c (15.08) → в апстриме fe215a8 (03.09) — **+36 коммитов**.
- turbo-tan: у нас main-b10369 (11.08) → в апстриме main-b10414 (07.09) — **+23 коммита**, но это всё ещё ~436 релизов позади mainline.

**Решение по turbo-tan:** не обновляем — его апстрим сильно отстал от mainline, а мы и так с него ушли. Остаётся замороженным резервом для TQ3_4S.

## Закрыто (сводка)

### A — приоритет (11 закрыто, 1 отменено)

| # | Вердикт | Отчёт |
|---|---|---|
| **A11** | DFlash n4: NIAH 4/4 до 249k, HumanEval 9/10, agentic 2/3 (Q2); Q3: 4/10, Q4: 5/10 | `RESULTS/2026-09-08_a11-dflash-stress.md`, `RESULTS/2026-09-14_a11-dflash-q3-stress.md` |
| **A12** | Qwen3.6 UD-Q3_K_XL: DFlash n4 vs MTP n3 — DFlash в 3.56× быстрее (74.3 vs 20.9 t/s) | `RESULTS/2026-09-18_q3-mtp-vs-dflash.md` |
| **A9** | свежий mainline `458681e`: +6.7% TG @64k, +0.5% @262k; стабильный 262k | `RESULTS/2026-09-08_a9-mainline-ab.md` |
| **A10** | DFlash n4: 145.15 t/s @64k, 122.03 @262k; 1.98x быстрее MTP n3 | `RESULTS/2026-09-08_a10-dflash-vs-mtp.md` |
| A1 | MTP mainline n3 = **+35%** (115 t/s) vs fork n2 +15% | `RESULTS/2026-08-17_mtp-mainline-vs-fork.md` |
| A2 | n-max sweep 1..6: оптимум **3** везде | ↑ |
| A3 | KV: q4_0 > q8_0 > bf16; bf16 только fallback при gibberish | `RESULTS/2026-08-20_a3-kv-bf16.md` |
| A4 | качество q4_0 ≡ q8_0 (book-тест), q4_0 быстрее и экономит 0.5 ГБ | `RESULTS/2026-08-20_booktest-a4-a5.md` |
| A5 | UD-Q2_K_XL выиграл у TQ3_4S → стек обновлён | ↑ + `RESULTS/2026-08-17_mtp-gpu-and-a5-part1.md` |
| A8 | presence_penalty **1.5** подтверждён (longgen t≥0.9, без потери TG) | `RESULTS/2026-08-29_a8-presence-penalty-q2xl.md` |
| A6 | ~~CUDA 13.2 gibberish~~ — ❌ не проверяем (12.x) | — |

### B — арсенал (12 закрыто, 1 отменено)

| # | Вердикт | Отчёт |
|---|---|---|
| **B18** | ik_llama `fe215a8` + `--defer-ple` на Windows: **эффекта нет** (18.39 vs 18.35 t/s); Linux-only | `RESULTS/2026-09-08_b18-ik-defer-ple.md` |
| B1 | ncmoe-свип: максимум **ncmoe=16** (~58–62 t/s, острый пик); «sweet-spot 32» НЕ подтверждён | `RESULTS/2026-08-26_b1-ncmoe-sweep-q4xl.md` |
| B2 | `-b 4096 -ub 4096` в ncmoe — заявка НЕ подтверждена (PP −13%, TG −8%) | `RESULTS/2026-08-28_b2-batch-ab-ncmoe16.md` |
| B7 | 512k `--parallel 2` жизнеспособен только под агентский LCP (2–4× цена) | `RESULTS/2026-08-21_512k-lcp-q2xl.md` |
| B11 | MTP на 512k: **n-max 2** на +11% быстрее n3 | `RESULTS/2026-08-29_b11-mtp512-nmax.md` |
| B12 | **fit-ctx должен = -c**, иначе веса в RAM (TG×2, PP×3.3) | `RESULTS/2026-08-28_b12-fitctx-q4xl.md` |
| B13 | 512k без mmproj — не горлышко, бонус −1.6 ГБ VRAM | `RESULTS/2026-08-29_b13-512k-nommproj-q2xl.md` |
| B14 | `--load-mode none` на 512k: **+14%** (при RAM ≥48 ГБ) | `RESULTS/2026-08-29_b14-loadmode-none-512k-q2xl.md` |
| B15 | q4_0 в 2.5–8× быстрее q8_0 на ≥100k (full-GPU 256k) | `RESULTS/2026-08-21_256k-ladder-q2xl.md` |
| B16 | реванш fit на locked-клоке: fit предпочтителен; EOS-баг кэша (грабли №15) | `RESULTS/2026-08-26_b16-ladder-q3xl-fullgpu.md` |
| B17 | разброс TG = глубина контекста + acceptance; температура — 3-й порядок | `RESULTS/2026-08-25_b17-tg-spread-q2xl.md` |
| B6 | ~~две GPU / -ot~~ — ❌ одна GPU | — |

### C — модели (9 закрыто, 2 отменено, 1 на будущее железо)

| # | Вердикт | Отчёт |
|---|---|---|
| **C14** | Bonsai 2 27B PQ2_0 (тернарная): 260k real-context (13.2 ГБ VRAM), LiveCodeBench Lite 70% (35/50) | `RESULTS/2026-09-21_bonsai2-pq2-benchmarks.md` |
| **C13** | Gemma-4-12B-v2 Q6_K+MTP: **MTP +2.26×** (25→56.6 t/s, n5@64k; n4 54 t/s @262k). **Max ctx 262k** — но только на mainline **50f068f** (на 34af94c assert при 262k). Оптим: KV q4_0, `-np 1`, MTP n4. Закрывает B4 (dense+MTP) | `RESULTS/2026-09-08_c13-gemma4-v2-mtp.md` |
| C1 | Qwen3.8-27B-i1 (ik_llama): QA 10/10, TG 18 t/s — dense-потолок | `RESULTS/2026-08-20_multi-model-battery.md` |
| C7 | GPT-OSS 20B MXFP4: PP **1662** (рекорд), но лимит контекста 131k | ↑ |
| C8 | North Mini Code UD-Q2_K_XL: TG 85/29 (128k), QA 10/10 | ↑ |
| C9 | Qwen-AgentWorld-35B: QA 10/10, fit **52.7 t/s** (ngl 99 давал 13.4) | ↑ |
| C10 | Gemma4 v2 Q6_K: QA 8/10, TG 24.6 — слабейший | ↑ |
| C11 | Q3_K_XL (17 ГБ, fit): **55.9/51.7** @123k — лучший компромисс fit-вариантов | ↑ |
| C12 | granite-4.2-8b: **решил многошаговую арифметику** (единственный), TG 46.2 @d0 | `RESULTS/qa_battery_0413.md` |
| C3 | ~~gemma-4-26B~~ — ❌ пропущен (пользователь) | — |
| C5 | ~~Hunyuan 80B~~ — ❌ плохая токенизация RU | — |
| C6 | Kimi K2 / Qwen3-235B — 📌 будущее железо (64+ ГБ) | — |

### D — методики (6/6 закрыто)

| # | Вердикт | Отчёт |
|---|---|---|
| D1 | book-тест внедрён; context-shift не выявлен (эпиграф не выдуман) | `RESULTS/2026-08-29_d1-book-test-q2xl.md` |
| D2 | Windows vs WSL2: **<2%** — «бешеный буст» Linux НЕ подтверждён | `RESULTS/2026-08-29_d2-windows-vs-wsl2-q2xl.md` |
| D3 | ollama-тезис «×3 медленнее» НЕ подтверждён (равен на d0, сливается на глубине) | `RESULTS/2026-08-31_d3-ollama-granite.md` |
| D4 | vision-аномалия UD-квантов НЕ воспроизведена (7/7 элементов) | `RESULTS/2026-08-30_d4-vision-q2xl.md` |
| D5 | KLD-методика внедрена (Q8_0 proxy): UD-Q3 KLD=0.034 в 2× ближе чем UD-Q2 (0.072) | `scripts/run_kld.sh` |
| D6 | `--no-mmap` НЕ дублирует RAM (на full-GPU безразличен) | `RESULTS/2026-08-31_d6-nommap-q2xl.md` |

## E — мониторинг (постоянная работа)

| # | Что отслеживать | При срабатывании |
|---|---|---|
| E1 | llama.cpp MTP «continually improving» | ~~пересобрать~~ → **сработало: выполняется в A9** |
| E2 | CUDA 13.3 для Ada | повторить сравнение 12.8 vs 13.3 |
| E3 | NVFP4 (Unsloth) | ❌ Blackwell only, для Ada неприменим |
| E4 | vLLM native Windows («×2 к llama.cpp») | новый рантайм-тест |
| E5 | ik_llama Windows-сборки (Thireus) | ~~обновить ik-рантайм~~ → **сработало: выполняется в B18** |
| E6 | LLM-рынок (Kimi K2, Qwen3-235B, Mistral-Medium-3.5-128B, granite-4.1, Qwen3.6-Plus) | кандидаты в C |
- [x] **C23:** ����������� ��������� Mirai-S 27B �� ���������� 100k-262k (RTX 4060 Ti 16 GB). ��������� ������� MTP vs MTP+N-gram (D3, D6, D15). �������� ���������� ��� D15 (�� 1.9 t/s) � ������� ������� �� 80 t/s ��� D4-D6. �������� ��������� ������� �� :11200.
