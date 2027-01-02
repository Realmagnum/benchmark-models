# TASKS — очередь проверок, гипотез и моделей

- **Tundra Ada AutoResearch** (`running`, 2027-01-01) — [программа EXP-008…040 и расписание](../tundra-rnd/PLAN.md), [журнал](../tundra-rnd/EXPERIMENTS.md). Радар каждые 6 часов. Завершить очередь на v0.3.0, отдельно проверить [переход на v0.3.1](../tundra-rnd/RESEARCH.md). Для #54 восстановить T=1 Q3_K. IQ4_XS: нужен контроль B6, патч 09 заблокирован SpillGate.

> Статус сверки на 2026-10-24: **C15, C16 и C18 закрыты; C17 остановлена на preflight и остаётся blocked до появления валидного `tq3_native` importer.** Наличие preflight-отчёта не означает, что conversion или inference выполнены.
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

- **QWEN4IQ4 — основной этап измерен:** Qwen4 UD-IQ4_XS на RTX 4060 Ti: llama.cpp и Strata, затем IQ2. [План](../experiments/QWEN4IQ4/plan.md). IQ4 и IQ2 проверены по SHA-256 и запущены; сопоставление, длинный контекст, quality smoke и кандидаты llama-swap описаны в [отчёте](RESULTS/2026-12-05_QWEN4IQ4-intake.md). Новый форк с IQ2-ядрами и полная проверка качества и устойчивости остаются открытыми.
  - **Следующий этап · backlog:** [QW4-01…04](../experiments/QWEN4IQ4/plan.md#backlog-оптимизации-для-16-гиб-2026-12-10) — бюджет KV/экспертов и MTP, новая Strata с IQ3, llama.cpp expert cache, qwen4_fast/DFlash2. Новых замеров нет.

- **SWIFTQWEN4 — Tundra против Strata: partial (2026-12-27).** [Замеры и повтор 247K](RESULTS/2026-12-27_SWIFTQWEN4-tundra.md). Проверены четыре профиля. Открыто: повтор агентских задач, качество и влияние бюджета рассуждений на второй проход.
- **SWIFTQWEN4 — Swift-Qwen4-35B-A3B против базы Qwen4-35B-A3B: passed (2026-12-14).** [Отчёт](RESULTS/2026-12-14_SWIFTQWEN4-swift-first.md). Оба GSQ-RCO IQ3_XXS с новой MTP-головой 7 Dec: Swift проверен 30/30 тензоров по патчу, IQ2/IQ4 Unsloth обновлены graft_mtp. Swift: 247K @ 2,8K tok/s prefill, 91–96 tok/s decode, 14,1 ГиБ VRAM, 5/6 quality при low и xhigh, один проход; база на 110K/247K делала второй проход (188 против 97 с). Лучший профиль — spec 3.

- **FROSTQWEN4 — Qwen4-35B-A3B FROST3.5 на Tundra v0.3.0: partial, пауза с 2027-01-01.** [окружение: `D:\!Projects\Tundra-release`, конфиг `qwen4.json`]. FROST3.5 (18,28 GiB) + общая n-gram таблица (10,73 GiB) + DFlash-2, INT8 KV, `--max-context 262144`; `prepare.py`: 901 тензор, 252 нативных, типы GGUF 160/161 (80/40) по спецификации FROST3.5. Smoke 3/3 (`17×23=391`, три цвета, связное предложение); cold 7,6–13 tok/s (хит кэша 95,7%), warm **87–119 tok/s** (100%), VRAM 14 664 MiB, RSS 10,79 GiB. Vision, `--cvec`, длинный контекст и FROST3/FROST4 не проверялись. **Следующий шаг:** matched `serve_bench` на тех же задачах, что QWEN4IQ4/SWIFTQWEN4 (`r1–r6`, `code-edit`/`json-write`/`diff-edit`, retrieval 180–247K, quality 6 задач), сравнить FROST3.5/FROST3/FROST4 и DFlash-2 против MTP4, оформить отчёт в `docs/RESULTS/`. Upstream: PR #93 (payload) и issue #95 (решение по удалённым докам) ждут ответа мейнтейнера. Сервер остановлен 2027-01-01.

- **MISTRAL5NANO — Mistral 5 Nano Preview (NemoChonk 95B-A7B) GSQ-RCO: partial (2026-12-20).** [План](../experiments/MISTRAL5NANO/plan.md), [manifest](../experiments/MISTRAL5NANO/manifest.yaml), [отчёт](RESULTS/2026-12-20_MISTRAL5NANO-intake.md). Выбран abliter8-ai GSQ-RCO mix-d200 51.66 ГБ (SHA `d8df7521…`), скачаны MTP Q8 и mmproj F16 (не тестировались). Runtime — mainline llama.cpp `3e09b63`, собран Ninja + CUDA 12.8 sm_89 (VS-генератор ошибочно брал nvcc 13.2 — отброшен). На стенде: `--load-mode none` обязателен (mmap+CPU override даёт 1.7–3.9 tok/s, loadnone — 22–28); рабочая конфигурация `--n-cpu-moe 30 -ub 2048 -fa on --reasoning-effort low` (без `--moe-cache-fit`: 617 МиБ кэша, decode ниже). 2K prefill 486.7 tok/s, decode 25.6–27.5; NIAH 3/3: 28K (24 746 ток., prefill 658, decode 25.6), 64K (58 096, 653, 23.6, VRAM 15 857 МиБ), 128K (121 896, prefill упал до 151 tok/s, decode 19.5, 807 с, VRAM 15 939, RSS 39 021 МиБ). Загрузка 81–85 с. Не проверялись MTP/vision/tools/256K/общая quality-батарея и устойчивость. Канал/диск: в ходе подготовки F: освобождено до ~106 ГБ (удалён UD-IQ2_XXS, `.cache`, `.ranges2`; маршрут IQ2 убран из llama-swap, бэкап `backups/iq2-xxs-removed-20261220/`).



**ORBITLM — OrbitLM-1.8B-Thinking (Ouro, 4 прохода): passed (2026-11-28).** [План](../experiments/ORBITLM/plan.md), [manifest](../experiments/ORBITLM/manifest.yaml), [отчёт](../docs/RESULTS/2026-11-26_ORBITLM-engines-quants-context.md) — в docs/RESULTS/. vLLM FP8 держит 26 624 токена (потолок 27 584 из-за отсутствия INT4 KV), llama.cpp из PR #29823 с квантованным KV — 32 768 нативно и 44 032 с yarn (needle PASS). MATH-500 50 задач: при 8192 токенах FP8 74.0%, Q8_0 68.0%, Q4_K_M 62.0% (при 4096 — 60/58/44); Q4 тратит на 30% больше токенов на задачу. CPU: 7.0/9.5 tok/s decode, 37–62 tok/s prefill, 14.7/11.5 ГиБ RAM на 32K. 3-проходный профиль измерен: prefill 3.0–5.8k, MATH-500 64.0% при 8192 — четвёртый проход важнее точности весов. Отклонение «CUDA 12.x» зафиксировано в manifest. MATH-500 50 задач: FP8 60.0%, Q8_0 58.0%, Q4_K_M 44.0% (18/18/28 обрезаний по 4096). [Отчёт](RESULTS/2026-11-26_ORBITLM-engines-quants-context.md).
**GIGACHAT4 — первичные замеры RustingStrata v1.8.0: partial (2026-12-09); quant-quality батарея готова, GPU-измерения качества не выполнены.** [План](../experiments/GIGACHAT4/plan.md), [manifest](../experiments/GIGACHAT4/manifest.yaml), [отчёт](RESULTS/2026-12-09_GIGACHAT4-engine-context.md), [runner](../experiments/GIGACHAT4/quality_suite.py). Q4_K_M на одной RTX 4060 Ti: decode 32–37 tok/s до 18K и 23–29 tok/s на 32K, cold prefill 350–470 tok/s от 2K до 32K, VRAM 14.9–15.5 ГиБ; прогноз обвала prefill из-за CPU-индекера до 32K не подтвердился. Не измерены llama.cpp-контроль, MTP, quality suite и reasoning-режим; частоты не фиксировались. Q3+ сравниваются попарно с официальным Q4_K_M на закреплённых GSM8K EN + MGSM RU test splits: deterministic sample, instant mode, greedy, numeric exact match, per-case outcomes и Wilson CI. Батарея runner-ready. Нераскрытый Xylolabs 7/7, их KL prompts/scorer и сторонние tool claims без воспроизводимых assets исключены.
**FLASHNEXT31 — оптимизация Unsloth завершена.** [Отчёт](RESULTS/2026-11-07_FLASHNEXT31-unsloth-optimization.md). Подтверждены 253697 входных токенов, 36/36 ответов за час, отдельные профили для скорости генерации и свежего входа.

**C26 — Sage APEX-I MiniPlus: running (2026-10-26).** Принята ветка sage-a15-apex-miniplus, head b6978566. [План](TASKS-SAGE-A1.5-APEX-MINIPLUS.md), [manifest текущего стенда](../experiments/C26/manifest.yaml). SHA256 и первичная текстовая интеграция MiniPlus проверены: baseline/MTP2, 3 повтора на 32K, SSE до 119940 входных токенов, retrieval 119965. Замеры длинного контекста 2026-10-28: [150K/192K](RESULTS/2026-10-28_c26-sage-long-context.md) — decode 35.3/32.1 t/s; [256K](RESULTS/2026-10-28_c26-sage-256k-stability.md) — 20.8-часовая нагрузка 6/6, retrieval exact, TG 24.7–25.5 t/s. Полная quality/agent battery остаётся открытой. [Intake-отчёт](RESULTS/2026-10-26_c26-sage-apex-intake.md). Проверки текущего Sage IQ3_S отделены от C26.

**SWIFT15 — Swift 1.5 Flash-Next: staged (2026-11-30; download verified, ожидает GPU).** [План](../experiments/SWIFT15/plan.md), [manifest](../experiments/SWIFT15/manifest.yaml). IQ2_XS = 68.15 GB; оба шарда скачаны и прошли SHA-256 (первая попытка pipeline 2026-10-26 остановилась на загрузке — [запись](RESULTS/2026-10-26_SWIFT15-initial.md)). HF CLI проверен в изолированном D:/AI/runtimes/hf-cli. Инференс не запускался. Pipeline выполняет SHA → pack → state gate → регистрацию → начальный A/B benchmark; большие quality suites и MTP остаются отдельным треком.

**LOOPEDQWEN4EXP — Looped-Qwen3.8-Flash-Next (адаптер 268 МБ поверх имеющейся базы GSQ-RCO IQ2_XS): passed (2026-12-09; прямой smoke t1/t2 PASS + через шлюз t2 200 после прогрева корневой 500 устранён обёртками run-looped-qwen4exp-*.cmd, отчёт RESULTS/2026-12-09_LOOPEDQWEN4EXP-smoke.md; записи config.yaml откачены — шлюз 36/0, обёртки, профили и evidence сохранены). Расширение до 256k (по запросу): прямое подтверждение движка t2 — /health max_context 262144 + POST 200 (comp=12); профили 256k + обёртки .cmd созданы и зарегистрированы в config.yaml (шлюз 38/2 с id 256k, 64k-пара из списка удалена; 256k — запрошенная рабочая способность, оставлена); отчёт дополнен разделом 256k.** [План](../experiments/LOOPEDQWEN4EXP/plan.md), [manifest](../experiments/LOOPEDQWEN4EXP/manifest.yaml). Форк движка `alesha-pro/Strata` ветка `feat/looped-qwen4exp` (commit `d16b9bb9`) собирается CUDA 12.8/sm_89 (флаг `--loop-adapter` отсутствует в установленном `engine-verified` 0.2.10 — проверено по бинарнику). Адаптер скачан в `D:\AI\models\hf\alesha-pro\Looped-Qwen3.8-Flash-Next` и SHA-256 совпал с таблицей карточки. Профили `looped-qwen4exp-strata*t{1,2}-1slot-iq2-xs*64k` подготовлены в `profiles/`, в постоянный список llama-swap не добавляются (правило 8K/16K/32K/64K-тестов); после теста записи, профили, алиасы и routing-члены удаляются. Smoke: порт :18110, greedy, 1 фактор (loop_passes).

**INKLING2 — Inkling-2-Mini GSQ-RCO IQ3_S на 16 GB: partial (2026-11-30; изначально 2026-11-29 был passed по объявленным gate).** [План](../experiments/INKLING2/plan.md), [manifest](../experiments/INKLING2/manifest.yaml). Архитектура `inkling2_loop` требует движка `maya-ik2` (не llama.cpp): собрана CUDA 12.8 / sm_89 сборка commit `262540e` (exe SHA-256 в manifest). Загрузка пака `alesha-pro/Inkling-2-Mini-GSQ-RCO-Uncensored-GGUF` выполнется parallel-range загрузчиком из-за низкой скорости HF на стенде. Порядок: smoke → короткая скорость → лестница контекста → максимум полезного контекста → DSpark/ablate как отдельные факторы. GPU освобождён остановкой `strata.exe` PID 43340 по согласованию с пользователем; сервис не перезапускать без явной просьбы. Результат: подтверждено 261 565 реальных токенов с NIAH 3/3 и двумя стабильными полными запросами; практический профиль 131 072 токена даёт 45.6 tok/s (с DSpark на коротком 114 tok/s), а 262K — лишь ~9 tok/s из-за вероятного offload'а экспертов в RAM. Дополнение 2026-11-30: проверен принудительный `--kv-streaming on --kv-resident 3/5/6`; он удерживает эксперты в VRAM, но на полном 262K даёт 4.8–9.6 tok/s (лучший 9.6 при N=6) — адекватной скорости нет. Причина — 8 полных KV-визитов × 262K позиций на токен; сравнение с Flash-Next 256K непрямое (другой движок и архитектура). Статус снижен до partial: quality suites не запускались, RAM/clock в исходных прогонах не семплировались (добавлены в новых). [Отчёт](RESULTS/2026-11-29_INKLING2-iq3s-16gb.md).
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

**C15 ✅ — закрыта.** SC117 APEX-I-Compact: native MTP n3 прошёл retrieval до 251,813 реальных токенов и получил 43/50 в LiveCodeBench Lite; DFlash n4 не достиг заданного порога скорости. Подробные критерии, протокол и ограничения: `docs/RESULTS/2026-09-30_c15-sc117-apex-mtp.md`.

---

**C16 ✅ — закрыта.** IQ4_XS + Q8nextn: native MTP n3 показал 73.28 t/s @64k; DFlash n4 — 50.29 t/s; retrieval обоих режимов прошёл до 246,622 токенов. Полная матрица и ограничения: `docs/RESULTS/2026-09-29_c16-localweights-iq4xs.md`.

---

**C17 ⚠️ BLOCKED — `varjosoft/Qwen3.6-35B-A3B-TQ-apex3` + конвертация MTP-головы в Q8_0 GGUF (~18.6 GB)**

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

**Статус (сверен 2026-10-24; исходный preflight 2026-09-30): blocked до внешнего разблокирующего изменения.** Отчёт доказывает, что проверенный тогда mainline-конвертер не имел importer для `tq3_native` и что inference/correctness/benchmark не выполнялись; наличие/отсутствие файлов сегодня из него не следует. Возобновить после read-only проверки актуального источника/конвертера, нового revision и успешного smoke. Детали и условия разблокировки: `docs/RESULTS/2026-09-30_c17-tqapex3-preflight.md`.

---

**C18 ✅ — закрыта.** DFlash2 n3 быстрее DFlash n4 на 64k (+7.9%), но нестабилен и существенно медленнее на 131k; DFlash n4 остаётся рекомендацией для длинного контекста. NIAH/coding/agentic/LCB для DFlash2 не выполнялись. Полный протокол, evidence и ограничения: `docs/RESULTS/2026-09-30_c18-dflash2-vs-dflash.md`; рабочие заметки по runtime/conversion — `docs/DFLASH2.md`.

---

Исходный порядок `C18 → C16 → C15 → C17` — исторический; завершённая часть закрыта, C17 остаётся blocked по preflight, а не ready-to-run.
Все три используют общий DFlash-драфт `Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf` как ускоритель.  
Скрипты базируются на `a11_dflash_quant_stress.py` + `bonsai_livecodebench_n1.py`.

---

### Ждут внешних событий (заблокированы)

| # | Задача | Почему ждём | Что делать, когда разблокируется |
|---|---|---|---|
| **A7** | mradermacher i1 vs unsloth UD на русском | не докачан файл модели | прогнать RU-батарею, сравнить с UD |

| **C2** | Qwen3-Coder-30B-A3B-2507 | не скачан | полный прогон батареи |

C4 из этой таблицы выполнен 2026-09-30; результат оставался на невлитой ветке до 2026-12-26 и перенесён в «Закрыто» → C.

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

### C — модели (10 закрыто, 2 отменено, 1 на будущее железо)

| # | Вердикт | Отчёт |
|---|---|---|
| **C4** | Qwen3.6-28B-REAP20-A3B Q3_K_M (llama.cpp mainline `458681e`, fit on, 262144, KV q4_0, без спекуляции): retrieval 5/5 на 128 717–251 811 реальных токенов, decode 37.2→24.9 t/s, VRAM 15 144 MiB. RU/agent smoke 4/5: неверный автор «Мастера и Маргариты», поэтому «русский не деградирует» по этому прогону не подтверждено. Выполнен 2026-09-30, в `main` возвращён 2026-12-26 из невлитой ветки. | `RESULTS/2026-09-30_c4-reap20-q3km.md` |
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
- [x] **C23:** Оптимизация инференса Mirai-S 27B на контекстах 100k-262k (RTX 4060 Ti 16 GB). Сравнение чистого MTP vs MTP+N-gram (D3, D6, D15). Фиксация деградации при D15 (до 1.9 t/s) и разгона кодинга до 80 t/s при D4-D6. Развёрнут гибридный профиль на :11200.


C26, 2026-10-28: ступени 150K/192K фактического входа измерены отдельно; [результат, гейты и ограничения](RESULTS/2026-10-28_c26-sage-long-context.md). 256K и полный C26 остаются открытыми.

C26 256K, 2026-10-28: 20.8 min ограниченного прогона; transport errors 0, retrieval failures []. [Измерения и ограничения](RESULTS/2026-10-28_c26-sage-256k-stability.md). Полный C26 остаётся running.
