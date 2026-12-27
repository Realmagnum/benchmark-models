# CHANGELOG — benchmark-models / srv-test

Только изменения стенда, профилей и методики с датой, причиной и проверкой. Исторические
результаты не переписываются: датированный отчёт остаётся снимком на свою дату.

## 2026-12-26 — репозиторий: ствол `main`, защита публикации, чистка сырых артефактов

- **Причина:** перед публикацией новых результатов — устранить расхождения карты (`README.md`,
  `docs/TASKS.md`, индекс отчётов), вернуть невлитую работу и убрать из Git то, что в нём
  быть не должно.
- **Возвращено:** C4 REAP20 — отчёт `docs/RESULTS/2026-09-30_c4-reap20-q3km.md`, runner'ы
  `scripts/c4_reap20_context_ladder.py` и `scripts/c4_ru_quality.py`. Работа 2026-09-30 лежала
  только в ветке; исходные файлы — в `D:/AI/evidence/benchmark-models/C4/20260930-reap20-q3km/`.
- **Карта:** `README.md`, `docs/TASKS.md`, `docs/RESULTS/README.md` синхронизированы
  (GIGACHAT4 — partial по отчёту 2026-12-09, C4 закрыт, ссылка на CHANGELOG);
  `experiments/LOOPEDQWEN4EXP/manifest.yaml` стал валидным YAML (три записи
  `gates.context_capacity` объединены).
- **Убрано из отслеживания:** 267 сырых логов и результатов (`scripts/*.log|json|jsonl`,
  `downloads/*.log`) — побайтовые копии с SHA-256 лежат в
  `D:/AI/evidence/benchmark-models/legacy-tracked/`, на стенде файлы остались на прежних
  местах. Отрывок `corpus/books/Лабиринт отражений.txt` — только локально (`.gitignore`).
- **Ветки:** `main` — единственная длинживущая ветка. Девять старых веток (история до
  маскирования) проверены по содержимому и удалены локально, четыре — на Gitea; резервная
  копия — `D:/AI/evidence/benchmark-models/_git-history/old-branches-20261226.bundle`.
- **Инструменты:** `scripts/repo_check.py` (`--pre`, `--post`, `--ci`), `scripts/check_links.py`,
  `scripts/publish_check.py` с `scripts/install_hooks.py` (хуки действуют на любой ветке),
  `scripts/publish.py` (публикация снимком дерева, только по явной просьбе),
  `.gitea/workflows/ci.yml`, общий harness `scripts/lib/bench/` и `templates/run.py`.
  `pre-commit` переписан на POSIX sh: под dash он молча пропускал большие файлы.
- **Правила:** `AGENTS.md` (раздел «Ветки и публикация»), `docs/EXPERIMENT_WORKFLOW.md`
  (раздел «Общий harness»).
- **Проверка:** 36 unit-тестов (`python -m unittest discover -s scripts/tests`) проходят на
  Windows и в Linux; `python scripts/repo_check.py --ci` — OK; сквозной тест защиты публикации
  (`scripts/tests/test_publish_guard.sh`) на временном клоне — 29 из 29. Публичное зеркало не
  менялось.

## 2026-12-14 — MTP-голова Qwen4: аудит, обновление, повторные тесты

- **Причина:** Qwen обновила MTP-голову Qwen4-35B-A3B 7 Dec 2026 (commit `e45bb952`); Unsloth
  перенесла её в GGUF (`MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf`, 2 006 805 984 B,
  SHA-256 `09ee7bbe…d660d7cf6`). Старый файл 1 913,8 МБ.
- **Аудит:** ISTA GSQ-RCO IQ3_XXS shard 1 — SHA `6c9edd5e…` = `new_sha256` из
  `mtp-patch-20261207.json`; Swift IQ3_XXS shard 1 — 30/30 тензоров `blk.40` байт-в-байт равны
  патчу (проверка `experiments/SWIFTQWEN4/check_mtp_head.py`).
- **Обновлено:**
  - внешний MTP-рантайм `D:/AI/models/qwen4-mtp-dec7/rt-q4_0` собран из нового Q8_0;
  - `qwen4-iq4-strata-256k.json`, `qwen4-iq4-strata-mtp2-256k.json` переведены на него;
  - `UD-IQ2_XXS` shard 1 — `graft_mtp.py`, новый SHA `a3279790…`;
  - `UD-IQ4_XS` shard 1 — `graft_mtp.py`, новый SHA `9ac1d6d2…` (trunk40/pack не затронуты).
- **Повторные тесты (старая → новая голова):**
  - llama.cpp IQ2, 73K, `-ub 512`: decode 36,5 → **43,3 tok/s** (+18,6%), драфты 290/877 → 331/718;
  - llama.cpp IQ2, 73K, `-ub 1024`: decode 34,2 → **38,1** (+11,4%), драфты 271/954 → 303/825;
  - Strata IQ4 MTP4, 188K: decode 93,8 → **119,1** (+27%), драфты 497/606 → 585/712;
  - Strata IQ4 MTP4, 247K: decode 87,9 → **98,4** (+12%), драфты 538/785 → 661/949;
  - Strata IQ4 MTP2, 188K: 103,4 → 104,8 (+1,4%); 247K: 89,5 → 91,3 (+2,0%);
  - Swift (голова уже была новая), 247K: spec2 91,2 → spec3 96,1 → **spec4 101,6**.
- **Вывод:** выигрыш новой головы сосредоточен в широких окнах проверки (spec 3–4), где
  принимаются 2-й и 3-й драфты; MTP2 почти не меняется. Для Qwen4 на 256K рекомендуется
  `--spec 4`; для llama.cpp длинных промптов — `-ub 1024` (TTFT 73K: 200 → 92 с ценой ~2 с decode).
- **Файлы:** `docs/RESULTS/2026-12-14_SWIFTQWEN4-swift-first.md`,
  `D:/AI/evidence/benchmark-models/SWIFTQWEN4/20261214-*`, `mtp-audit.md`.

## 2026-12-13 — Qwen4 Strata: prefill chunk

- `qwen4-iq4-strata-256k.json`, `qwen4-iq4-strata-mtp2-256k.json`: `--prefill 512` → `auto:8192`
  (бэкапы `*.bak-20261213`).
- **Причина:** на 188K prompt TTFT 194 → 78 с, prefill 975 → 2 438 tok/s, decode без изменений,
  пик VRAM тот же 14 150 MiB.
- **Проверка:** `D:/AI/evidence/benchmark-models/SWIFTQWEN4/20261213-baseline-iq4/`.
- **llama.cpp:** тот же эффект через `-ub`: IQ2 на 73K дал 362 → 792 tok/s (TTFT 200 → 92 с) при
  `-ub 1024`; `-ub 2048` регрессирует (392 tok/s). В конфиг пока не внесено.

## 2026-12-12..14 — SWIFTQWEN4 (эксперимент)

- Заведён `experiments/SWIFTQWEN4/`: Swift против ISTA GSQ-RCO IQ3_XXS, 247K, MTP, quality.
- Swift: 247 531 токен, 2 791 tok/s prefill, 91–102 tok/s decode, 14,1 ГиБ VRAM, quality 5/6.
- База на 110K/247K делала второй проход (thinking-бюджет 512) — 188 с против 97 с у Swift.
- Отчёт: `docs/RESULTS/2026-12-14_SWIFTQWEN4-swift-first.md`.

## 2026-12-14 (позже) — llama-swap: Swift-маршруты и -ub 1024

- Добавлены два маршрута Swift-Qwen4-35B-A3B GSQ-RCO IQ3_XXS (256K, vision, tools):
  qwen4-35b-a3b*swift-iq3-xxs-mtp4-1slot*256k (MTP4, prefill auto:8192, INT8 KV) и
  qwen4-35b-a3b*swift-iq3-xxs-dflash2-1slot*256k (DFlash2 q4_0-sel4, fp16 KV resident 4096,
  expert cache 7000 per layer, PLE direct). Оба в GPU-группе; профили
  profiles/swift-qwen4-iq3-xxs-256k.json, profiles/swift-qwen4-dflash2-256k.json.
- llama.cpp IQ2: добавлен -b 2048 -ub 1024 (TTFT на 73K: 200 → 92 с, decode 43,3 → 38,1 tok/s;
  для коротких промптов лучше ub512).
- Освобождено место: удалён подготовленный base trunk40+pack (15,8 ГиБ); сырой ISTA-шард и
  профили сохранены, pack пересобирается qwen4_split_gguf.py + iq_pack.py за ~4 мин.

## 2026-12-14 — SuperLogic Swift DFlash2: тест

- Репозиторий SuperLogic/Swift-Qwen4-35B-A3B-GSQ-RCO-Dflash2-GGUF содержит один квант —
  GSQ-RCO IQ3_XXS (оптимальный для 16 ГБ); trunk40 байт-в-байт совпал с нашим
  (SHA-256 14366e76…), поэтому качать 15 ГБ не пришлось.
- Скачаны только DFlash2-голова dflash2-q4_0-sel4.pack (222,7 МБ, SHA 5998c272…) и
  expert profile; PLE — наш UD-IQ4_XS shard 2; pack — наш (в репозитории pack без dense.bin,
  но trunk40 идентичен, поэтому наш pack от него валиден); движок 0.1.79, drafting: dflash2,
  --draft-conf 0.5, spec 6, suffix/lookup chain.
- Результаты (Swift, IQ3_XXS): JSON 60 объектов — DFlash2 **205,4 tok/s** (1122/1339) против
  MTP4 173,2 (1047/1097); проза 56K — 88,7 против 105,2; 247K retrieval — 86,1 против 101,6.
  Prefill DFlash2 1,9K против 2,8–3,3K (expert cache ограничивает chunk); VRAM 13,0 против 14,1 ГиБ.
- Вывод: DFlash2 — отдельный маршрут для кода/JSON/структурированного вывода; MTP быстрее на
  прозе и длинном контексте. Оба используют одни веса, качество одинаковое.
- Evidence: D:/AI/evidence/benchmark-models/SWIFTQWEN4/20261214-dflash2/.

## 2026-12-14 — исправление учёта prefill у двухпроходных запросов

- В `result.json`/events.sse сервер отдаёт prompt_per_second = prompt_n / prompt_ms, где при
  втором проходе (дописывание reasoning) prompt_ms — сумма обоих чтений, а prompt_n — только
  первое. У Swift 208K: 208387 / 143490.9 ms = 1452.3 — артефакт; движковые проходы дали
  2910.9 tok/s (208 387 токенов, 71 589 мс) и 2905.6 tok/s (208 917 токенов, 71 902 мс),
  0 токенов из кэша. TTFT 71,8 с — только первый проход; wall 153,8 с — оба.
- Аналогично у базы на 110K (клиентские 1584.5 против движковых 3174/3176) и 247K
  (1400.3 против 2789/2818).
- В отчёте docs/RESULTS/2026-12-14_SWIFTQWEN4-swift-first.md таблица уже содержит per-pass
  значения; добавлен раздел «Аудит строки 208 387». В таблицах использовать только engine.log.

## 2026-12-14 — контекст 1M у Swift (Strata 0.1.79)

- Метаданные Qwen4: context_length = 1048576; прежние 256K — ограничение 16 ГиБ VRAM.
- Испытан --kv-resident 20480 (KV streaming из pinned RAM) + int8 KV:
  - 512K, prompt 474 647: prefill 2 287 tok/s, decode **103,3 tok/s**, TTFT 208 с, пик 14 147 МиБ, KV 5,16 ГиБ RAM;
  - 1M, prompt 902 114: prefill 1 728 tok/s, decode **77,9 tok/s**, TTFT 523 с, пик 14 153 МиБ, KV 10,31 ГиБ RAM;
  - для сравнения: 512K q4_0 в VRAM — 90,8 tok/s; 1M q4_0 — 59,2 tok/s.
- llama-swap: маршрут qwen4-35b-a3b*swift-iq3-xxs-mtp4-1slot*1m (max-context 1048576, int8,
  kv-resident 20480, prefill auto:8192, spec 4); профиль profiles/swift-qwen4-iq3-xxs-1m.json.
  DFlash2-маршрут оставлен на 256K (его конфиг под 8 ГиБ).
- Задача r6-bytes в quality smoke признана неоднозначной (floor 35 / ceil 36); ошибка Swift —
  отсутствие множителя 8 бит/байт на обоих effort (ответы 3 и 5).
- Evidence: D:/AI/evidence/benchmark-models/SWIFTQWEN4/20261214-context/.

## 2026-12-15 — DFlash2 + prompt lookup

- A/B на copy-heavy code-edit (4 739 выходных токенов, все ответы верны):
  DFlash2 lookup off 174,1 tok/s (33,6 с) → suffix only **276,7** (21,1 с) → suffix+chain 232,3 (24,3 с);
  MTP4 lookup off 174,4 (29,1 с) → on 244,2 (21,4 с).
- --lookup-chain 4 поверх DFlash2 снижает скорость (276,7 → 232,3): chain-окна (681 против 291)
  уменьшают принятие suffix-драфтов (3513/3571 против 4220/4289).
- В profiles/swift-qwen4-dflash2-256k.json выставлено --lookup-chain 0; suffix 4,
  lookup-max-t 16, sizes 4,8,12,16 сохранены. Описание маршрута обновлено.
- На прозе lookup почти не срабатывает: на 247K 11–26 принятых suffix-драфтов из ~600 генераций.
- Evidence: D:/AI/evidence/benchmark-models/SWIFTQWEN4/20261215-lookup/.

## 2026-12-15 — --parallel 2, lookup на 512K, KV streaming

- **Две параллельные сессии** (parallel_bench.py, профиль par2-128k: Swift IQ3_XXS MTP4 spec4,
  131072 контекста на слот, int8 KV streaming 20480, conversation cache 8192 MiB, prompt-cache 4):
  - холодный одновременный старт 2×52,8K: A TTFT 16,6 с / 23,1 с всего; B 18,9 с / 21,8 с
    (B взял 49 152 токена из чекпоинтов A — общий префикс);
  - тёплые follow-up обоих слотов одновременно: A cached 53 011 из 53 035, TTFT 1,83 с;
    B cached 52 946 из 52 970, TTFT 0,85 с; total 3,06 с; в логе 
estored 53011 tokens in 66.3 ms,
    batch avg 1,98 rows/window.
  - В 1M-маршрут добавлены --conversation-cache-mib 8192 --conversation-cache-slots 4 --prompt-cache 4.
- **Copy-heavy на 512K** (prompt 473 434, вывод 4 739, правка скрипта в конце документа):
  - DFlash2 без lookup: 122,6 tok/s, total 339,7 с;
  - DFlash2 suffix (fp16 KV, resident 4096): 190,8 tok/s, total 327,5 с, но **OVERFLOW (too few
    resident cells)**: 11,3 ГиБ чтений из RAM; suffix drafts 4195/4264;
  - DFlash2 suffix, int8 KV resident 20480: 194,9 tok/s, total 249,9 с, peak 13 557 МиБ;
  - MTP4, int8 streaming 20480 (1M-маршрут): **180,9 tok/s, total 234,7 с** (prefill 2278 против 2104).
  - Вывод: на 512K MTP быстрее по total, DFlash2 быстрее по decode; suffix lookup даёт +55-59% decode.
- **DFlash2-маршрут**: --kv int8 --kv-resident 20480 (было fp16/4096 — движок писал OVERFLOW и на
  256K: 82,84% попаданий, 3,8 ГиБ из RAM).
- Evidence: 20261215-parallel2/, 20261215-lookup-512k/.

## 2026-12-15 — тесты движков: alesha-pro main и Project Maya (сборка sm_89)

- Собран lesha-pro/Strata main (ead3842, 07.12) под CUDA 12.8 / sm_89 / q4_lite:
  D:/AI/projects/alesha-main/build-sm89/Release/strata.exe (73,8 МБ).
- Сравнение с официальным 0.1.79 на Swift IQ3_XXS, MTP4, одинаковые промпты:
  - 53K: prefill 3398 против 3314 (+2,5%), decode 100,7 против 107,2 (-6%), total 20,2 против ~20,2;
  - JSON 60 объектов: 169,2 против 173,2 tok/s (-2,3%), total 8,7 против 8,5 с;
  - 247K: prefill 2873,9 против 2794,2 (+2,9%), decode 99,8 против 101,6 (-1,8%), TTFT 86,6 против
    89,0 с, total 93,8 против 96,0 с (-2,3%).
  - Вывод: на 4060 Ti значимого ускорения нет (~±3%), DFlash2-специфичные фичи форка (shadow JSON/diff
    drafter, --prefill-head-alias) не проверялись.
- Собран Project Maya v1.2.16 maya-qwen4moe (CUDA 12.8 / sm_89):
  D:/AI/projects/maya-main/build-q4/Release/maya-qwen4moe.exe (78,8 МБ). --info на нашем Swift shard 1
  + UD PLE IQ4_NL: family=qwen4, 40 слоёв, ctx_train 1048576, mtp usable — файлы читаются. Скоростной
  прогон не выполнялся (нужен запуск через его stdio-протокол/сервер).
- PR #9472 (Ada split top-k) и #9747 (AD102) не собирались.

## 2026-12-15 — агентские/кодовые тесты и фичи alesha-pro

- Payload-набор steps-agent.json: code-edit (вывод файла целиком, 4 739 ток.), json-write (JSON-строка
  с экранированием всего файла, ~6 500 ток.), diff-edit (unified diff, ~200 ток.).
- Официальный 0.1.79 (int8 streaming): MTP4 — code 20,9 с / 249,2 tok/s; json 36,8 с / 180,0;
  diff 3,1 с / 147,8. DFlash2 suffix — code 22,5 / 281,2; json 49,6 / 136,5; diff 3,9 / 144,1.
  DFlash2 chain4 — code 20,1 / 281,2; json 47,5 / 142,9; diff 3,5 / 136,1 (на агенте chain4 не вредит,
  на JSON/diff чуть быстрее suffix, но на старом fp16/res4096 профиле ранее было −16%).
- **alesha-pro main, DFlash2 без alias (shadow JSON/diff drafter, SuffixDrafter v5):**
  code 21,1 с / 301,7; **json 32,0 с / 216,4** (+58% к официальному DFlash2, +20% к MTP4; драфты
  5276/7132 против 4174/7974); diff 3,6 с / 151,5. Тот же профиль, что у официального (cache 7000,
  per-layer, 256K), отличается только движком.
- **--prefill-head-alias** требует --short-read 0 и на 4060 Ti резко замедляет prefill:
  MTP4 alias — PP 324–862 tok/s (code/json/diff total 36,3/37,5/7,4 с), 247K — PP 1237 против 2874,
  TTFT 200,6 против 86,6 с; DFlash2+alias+cache auto — json TG 190,5, total 40,4 с. Не использовать.
- llama-swap профили Swift 1M и DFlash2: --conversation-cache-mib 16384 --conversation-cache-slots 8
  --prompt-cache 8.
- Evidence: 20261215-agent/, 20261215-alesha/247k-alias/.

## 2026-12-15 — одновременная генерация на 2 слотах и проверка RAM-кэша

- Профиль par2-128k (Swift IQ3_XXS MTP4 spec4, 131072 на слот, int8 streaming 20480, conversation
  cache 8192 МиБ, prompt-cache 4, parallel 2). Два разных документа (TANGERINE-4820 / VERMILLION-7391),
  одновременная генерация JSON ~1.7K и ~1.6K токенов:
  - без --batch-mtp: batch 1733 окна, avg 1.85 строки, 16.18 мс/окно → **~114 tok/s суммарно**
    (~57 на слот в общем окне); runtime-оценки: A 42,3, B 66,0 tok/s.
  - с **--batch-mtp**: batch 795 окон, avg 3.27 строки, 25.06 мс/окно → **~130,5 tok/s суммарно**
    (+14%), ~65 tok/s на слот; драфты приняты 618/632 (A) и 770/793 (B).
- Сохранение/восстановление:
  - park A 54 439 ток. → 1,03 ГБ RAM за 334 мс, B 40 518 → 0,79 ГБ за 247 мс, evictions=0;
  - возврат к A: 56 170 reused + 27 read, TTFT **0,84 с**, cached_tokens 56 170, ответ TANGERINE-4820;
  - возврат к B: restored 42 106 ток. за 56,3 мс, TTFT **0,58 с**, cached 42 106, ответ VERMILLION-7391;
  - с --batch-mtp возврат A: cached 56 305, TTFT **0,166 с**; B: 42 082, 0,85 с — ответы верные,
    изоляция сессий не нарушена;
  - устаревший снапшот после follow-up заменяется (dropped superseded snapshot … extended by …).
- Эвикция: --conversation-cache-slots 2, три сессии A/B/C → evictions=1, A вытеснена (bytes
  1,84 → 1,00 ГБ). При prompt-cache 4 возврат к A всё равно получил 56 170 ток. из checkpoint pool
  (TTFT 0,67 с); при --prompt-cache 0 — cached 0, TTFT 17,1 с (полное перечитывание), ответ всё
  равно верный. Деградация при вытеснении корректная.
- Evidence: 20261215-parallel2-cache-r2/, -r3-batchmtp/, 20261215-parallel2-evic/,
  20261215-parallel2-evic-noprompt/.

## 2026-12-15 — alesha main + DFlash2 + shadow drafter: 2 слота и RAM-кэш

- Профиль alesha-dflash2-par2: движок alesha-pro main (sm_89), DFlash2 pack, int8 KV streaming
  20480, expert-cache 7000/per-layer, suffix 4, lookup-chain 0, parallel 2, conversation cache
  8192 МиБ / 4 слота, prompt-cache 4. Тот же тест двух сессий: TANGERINE-4820 (54 438 промпт)
  и VERMILLION-7391 (40 518 промпт), JSON ~1.6–1.8K токенов.
- Одновременная генерация: batch 564 окна, avg 5.18 rows/window, 41.87 мс/окно → **~123,7 tok/s
  суммарно** (~62 на слот в общем окне); A 1757 ток. / total 70,69 с, B 1582 ток. / total 66,18 с,
  wall 70,7 с. С --batch-mtp: 567 окон, 5,16 строк, 41,80 мс → ~123,4 tok/s (прироста нет),
  wall 68,9 с. MTP-принятие 1917/1007 slot-windows (190%) — индикатор нескольких токенов на
  slot-window при DFlash2/shadow.
- RAM-кэш: park A 54 438 → 0,98 ГБ за 379 мс, B 40 519 → 0,74 ГБ за 280 мс (bytes=1,72 ГБ,
  evictions=0); возврат A — reused 56 194 + 27 read, TTFT **0,234 с**, cached 56 194, ответ
  TANGERINE-4820; возврат B — restored 42 099, TTFT **1,133 с**, cached 42 099, ответ
  VERMILLION-7391; с --batch-mtp A 0,272 с / B 0,876 с. Сессии изолированы, кэш корректен.
- Сравнение: на одном слоте shadow JSON 216,4 tok/s, на двух слотах суммарно ~124 tok/s
  (~57% от одного слота) — похоже на GPU-контеншн (суммарный выигрыш от параллельности есть,
  но per-slot скорость падает).
- Evidence: 20261215-parallel2-alesha-dflash2/, 20261215-parallel2-alesha-dflash2-batchmtp/.

## 2026-12-15 — таблицы лучшего setup на двух слотах и маршрут в llama-swap

- Отчёт `docs/RESULTS/2026-12-14_SWIFTQWEN4-swift-first.md` дополнен разделом «Лучший setup:
  alesha main + DFlash2 + shadow, два слота»: таблицы суммарного decode по окнам batch, скорости
  каждого слота (A/B), park/restore RAM-кэша с кодами ответов и сравнения с официальным MTP4.
- Презентация `docs/PRESENTATION-2026-12-15.html` и `.pdf`: добавлен слайд 8 «alesha + DFlash2 +
  shadow: ~124 tok/s на два слота» (всего 11 слайдов), нумерация обновлена, PDF перегенерирован.
- llama-swap: добавлен профиль `profiles/swift-qwen4-dflash2-shadow-2slot-256k.json` (alesha-pro
  main exe/control, DFlash2 + shadow, parallel 2, max-context 262144, int8 KV resident 20480,
  conversation cache 16384 MiB / 8 slots, prompt-cache 8, expert-cache 7000 per-layer, PLE direct,
  CPU vision) и маршрут `qwen4-35b-a3b*swift-iq3-xxs-dflash2-shadow-2slot*256k` в `config.yaml`,
  добавлен в routing-группу gpu. Старый маршрут официального DFlash2 0.1.79 оставлен как baseline,
  его описание исправлено с fp16/resident 4096 на int8/resident 20480.
- Шлюз llama-swap запущен через `LlamaSwapLocal`; `/v1/models` отдаёт 43 модели, включая новый
  маршрут `qwen4-35b-a3b*swift-iq3-xxs-dflash2-shadow-2slot*256k`.
- Причина: результаты двухслотовой генерации лучшего setup были только в CHANGELOG, а в llama-swap
  не было профиля с shadow-драфтером и parallel 2.
- Evidence: `20261215-parallel2-alesha-dflash2/`, `20261215-parallel2-alesha-dflash2-batchmtp/`.

## 2026-12-15 — 1M-варианты DFlash2/shadow, полезные 1M-профили и аудит MTP-головы

- **Причина:** ограничение 256K в DFlash2-профилях было наследием старого fp16/4096 конфига
  под 8 ГиБ. После перехода на int8 KV + `--kv-resident 20480` DFlash2 проверен на 512K
  (copy-heavy: 194,9 tok/s decode, 249,9 с total) и использует тот же KV streaming, что и 1M MTP4.
- **llama-swap: добавлены 4 профиля и маршрута (все в GPU-routing group):**
  - `qwen4-35b-a3b*swift-iq3-xxs-dflash2-1slot*1m` — `profiles/swift-qwen4-dflash2-1m.json`
    (официальный 0.1.79, parallel 1, max-context 1048576, int8/20480, cache 16384 MiB / 8 / 8);
  - `qwen4-35b-a3b*swift-iq3-xxs-dflash2-shadow-1slot*1m` —
    `profiles/swift-qwen4-dflash2-shadow-1slot-1m.json` (alesha main, DFlash2 + shadow, parallel 1,
    1048576, int8/20480, cache 16384 MiB / 8 / 8);
  - `qwen4-35b-a3b*swift-iq3-xxs-dflash2-shadow-2slot*1m` —
    `profiles/swift-qwen4-dflash2-shadow-2slot-1m.json` (alesha main, parallel 2, 1048576;
    движок резервирует 10,31 ГиБ pinned RAM на слот, на 64 ГиБ хосте предупреждает о запасе RAM);
  - `qwen4-35b-a3b*swift-iq3-xxs-mtp4-2slot*1m` —
    `profiles/swift-qwen4-iq3-xxs-mtp4-2slot-1m.json` (официальный 0.1.79, parallel 2 +
    `--batch-mtp`, MTP4 Dec-7, 1048576; +14% суммарно на двух JSON по 2-slot тесту).
- **Смоуки `serve_bench` (56 prompt → 5 токенов, ответ `3555`, stop, `/health` context 1048576):**
  TTFT/total/GPU peak — 0,63/0,74 с/14 221 МиБ (DFlash2 1slot 1M),
  0,725/0,83 с/14 343 МиБ (shadow 1slot 1M), 4,519/4,85 с/14 889 МиБ (shadow 2slot 1M),
  11,665/14,10 с/14 081 МиБ (MTP4 2slot 1M `--batch-mtp`).
  Evidence: `D:/AI/evidence/benchmark-models/SWIFTQWEN4/20261215-1m-smoke-*`.
  Ограничение: длинный 1M NIAH для DFlash2/shadow не прогонялся (только smoke); 902 114-токенный
  retrieval остаётся за официальным MTP4 1M.
- **Аудит MTP-головы в профилях:** IQ4 MTP4/MTP2 и Swift уже переведены на
  `D:/AI/models/qwen4-mtp-dec7/rt-q4_0`, `--mtp-q4 all`, spec 4/2 (118/98 tok/s IQ4 после замены;
  Swift spec4 101,6 на 247K); llama.cpp IQ2 использует пропатченный `graft_mtp.py` shard 1
  (`a3279790…`), `--spec-type draft-mtp --spec-draft-n-max 4 -b 2048 -ub 1024`. DFlash2/shadow
  MTP-голову не используют (DFlash2 заменяет MTP). Описания IQ4-маршрутов в `config.yaml` обновлены.
- **Документация:** в отчёт добавлен раздел «1M-варианты профилей и аудит MTP-головы», в
  презентации обновлены слайды 8 и 11, PDF перегенерирован (11 слайдов).
- **Проверка:** шлюз `LlamaSwapLocal` запущен, `/v1/models` отдаёт 47 записей, включая все 4 новых
  маршрута; `python`-валидация YAML и профилей — OK, все члены routing-группы существуют.
- Evidence: `20261215-1m-smoke-dflash2-official/`, `20261215-1m-smoke-shadow-1slot/`,
  `20261215-1m-smoke-shadow-2slot/`, `20261215-1m-smoke-mtp4-2slot/`.

## 2026-12-15 — аудит Qwen4-профилей llama-swap и IQ4 MTP4 1M

- **Проверены все 11 Qwen4-маршрутов llama-swap** (Swift, IQ4 Strata, llama.cpp IQ2) против находок
  сессии; таблица сравнения — в отчёте, раздел «Аудит Qwen4-профилей llama-swap».
- **IQ4 Strata 256K (`qwen4-iq4-strata-256k.json`, `...-mtp2-256k.json`):** было
  `--conversation-cache-mib 0`; включён `--conversation-cache-mib 16384 --conversation-cache-slots 8
  --prompt-cache 8` (по итогам RAM-кэша: возврат 0,234/1,133 с, evictions=0; флаги приняты движком в
  smoke IQ4 1M). MTP2 после новой головы доминируется MTP4 (119,1/98,4 против 104,8/91,3 tok/s) —
  оставлен как comparison-профиль.
- **Добавлен отдельный IQ4 MTP4 1M:** профиль `profiles/qwen4-iq4-strata-mtp4-1m.json` и маршрут
  `qwen4-35b-a3b*strata-iq4-xs-mtp4-1slot*1m` (MTP4 Dec-7, spec 4, int8 KV + `--kv-resident 20480`,
  max-context 1048576, prefill auto:8192, expert-cache auto/12 GiB, PLE RAM, cache 16384/8/8,
  CPU vision). Smoke 56→5 токенов «3555»: TTFT 0,426 с, total 0,594 с, GPU peak 14 155 МиБ, KV
  10,31 ГиБ pinned, expert cache 5247; `/health` max_context 1048576. Evidence:
  `D:/AI/evidence/benchmark-models/SWIFTQWEN4/20261215-iq4-mtp4-1m-smoke/`.
  Длинный 1M retrieval на IQ4 не прогонялся (движок пишет то же предупреждение о trained context
  262144, что и Swift 1M).
- **Остальное без изменений:** Swift 1M, DFlash2/shadow уже соответствуют находкам (1M, int8/20480,
  prefill auto:8192, spec 4/6, cache 16384/8/8, DFlash2 suffix4/chain0/max-t16); llama.cpp IQ2 уже
  с graft MTP Dec-7 и `-b 2048 -ub 1024`; `-ub 512` быстрее decode (43,3 против 38,1), но хуже
  prefill, оставлен как описанный tradeoff; `--prefill-head-alias` вреден и не включён.
  `--draft-conf 0.7` в DFlash2-профилях перекрывается сервером на 0.5 (фактически измерялся 0,5).
- **Проверка:** шлюз `LlamaSwapLocal` запущен, `/v1/models` — 48 записей, включая
  `qwen4-35b-a3b*strata-iq4-xs-mtp4-1slot*1m`; YAML и routing-члены валидны.
- Evidence: `20261215-iq4-mtp4-1m-smoke/`; профили llama-swap — локальные файлы (у репозитория
  llama-swap нет настроенного remote).

## 2026-12-16 — Betelgeuse v0.10.1: сборка на Windows/SM89 и тесты Qwen4

- **Собрано:** Betelgeuse-AI/Betelgeuse тег `v0.10.1` (`14e996a`) в `D:\AI\projects\betelgeuse\build-sm89`:
  MSVC 19.44, CUDA 12.8.93, `GGML_CUDA_ARCHITECTURES=89`, `CMAKE_CUDA_ARCHITECTURES=89`,
  `GGML_CUDA_CCCL_VERSION=v3.3.4`, `LLAMA_BUILD_INKLING2_ENGINE=OFF`; `bel-server.exe --version`
  = 0.10.1 (build 1, commit 14e996a). Без локальных правок v0.10.1 не собирается/не запускает
  host-store на Windows/SM89; патч `experiments/SWIFTQWEN4/betelgeuse-sm89.patch` (5 файлов):
  `#ifndef _WIN32` для POSIX pread-блока, `llama` CUDA_ARCHITECTURES 86→${CMAKE_CUDA_ARCHITECTURES},
  разрешение Ada в tiled-QSA (upstream только GA10X), compact tile (dense=false, width=32) и
  расширенный лимит plan() в host-store.
- **Модели:** уже скачанные UD-IQ4_XS (shard1+shard2 PLE) и Swift IQ3_XXS (shard1 + UD PLE)
  загрузились; скачан Sagittarius-A DFlash2 MXFP4 (221 253 280 B, SHA `98f618f2…` совпал).
- **Скорость (legacy 32K, DFlash2+Sagittarius-A, batched verifier):** Swift: code-edit
  103,1 tok/s (49,4 с), json-write 70,9 (91,4 с), diff-edit 70,3 (6,05 с), prefill 1,5–1,9K;
  UD-IQ4_XS: 77,4 / 47,4 / 50,9 tok/s, prefill 1,7–1,8K (первый запрос 462). Против нашего
  Strata alesha Swift DFlash2+shadow (301,7/216,4/151,5 tok/s, 21,1/32,0/3,6 с) Betelgeuse в
  2–4 раза медленнее; llama.cpp IQ2-маршрут (38–43 tok/s decode) Betelgeuse обгоняет, но
  Strata остаётся быстрее.
- **Длинный контекст:** legacy UD-IQ4_XS на 128K (`-c 131072`, cache 2048): prompt 109 813,
  prefill 1230 ток/с, TTFT 89,5 с, decode 32,7, total 120,8 с, peak 13 956 MiB;
  на 256K (`-c 262144`, cache 1024, reasoning off): prompt 247 524, prefill 1564, TTFT 158,5 с,
  decode 19,7, total 179,9 с, stop, ответ по 4 пунктам (peak 14 894 MiB, RSS 17,4 ГиБ);
  с reasoning high — TTFT 221,4 с, decode 20,7, length. Наш Strata Swift 1M: 512K 2287/103,3,
  1M (902K) 1728/77,9.
- **BasinKV 512K:** с локальным Ada-патчем smoke 56 ток. проходит, но populated 52 785 ток. —
  prefill 153 ток/с, decode **4,05 tok/s**, total 471 с; 474K — ~94 ток/с prefill, за ~40 мин
  обработано 225K/474K, прогон прерван (прогноз ~84 мин prefill). Upstream 512K populated не
  квалифицирует; на SM86/GA10X цифры иные, наш SM89-путь непрактичен.
- **Качество (6 exact-answer, no-spec):** Swift и UD-IQ4_XS на Betelgeuse — **5/6** low и
  **5/6** xhigh (ошибка r6-bytes: 12/36; strict-ключ 35, 36 допустим при ceil); Strata Swift — 5/6
  low/xhigh. Качество на этом малом наборе не хуже.
- **Вывод:** для нашего 4060 Ti/Windows-стенда Betelgeuse не даёт преимущества и в llama-swap не
  добавлен; сборка/патч/скрипты/профили и evidence сохранены для будущих версий. Native Inkling
  не тестировался (Linux-only и checkpoint не скачан).
- **Файлы:** `docs/RESULTS/2026-12-16_BETELGEUSE-qwen4-windows-sm89.md`,
  `experiments/SWIFTQWEN4/betelgeuse_bench.py`, `profiles/betelgeuse/`,
  `betelgeuse-sm89.patch`; evidence `D:/AI/evidence/benchmark-models/SWIFTQWEN4/20261216-betelgeuse-*`.

## 2026-12-16 — V1004X: инструкция по развёртыванию лучшего Qwen4-профиля на 4× V100 + 512 ГБ RAM

- **Причина:** нужен воспроизводимый план для агента: поднять лучший одиночный агентский
  профиль (`swift-qwen4-dflash2-shadow-1slot-1m`: alesha-main + Swift IQ3_XXS + DFlash2 pack +
  shadow SuffixDrafter v5, 1 слот, 1M) на 4× Tesla V100 + 512 ГБ RAM и оптимизировать его под
  sm_70/4 GPU, не меняя модель/квант/PLE/pack.
- **Документ:** `docs/V1004X-DEPLOY.md`. Содержит: identity артефактов (Swift trunk40 SHA
  `14366e76…`, PLE UD-IQ4_XS shard 2, DFlash2 pack `5998c272…`), эталонный профиль и его
  адаптацию под Linux/4 GPU (убрать `CUDA_VISIBLE_DEVICES` из env, `gpu: [0,1,2,3]`,
  `layer_split: auto`), сборку `strata` sm_70 с CUDA 12.x (`STRATA_EXPERIMENTAL_SM60=ON`,
  `CMAKE_CUDA_ARCHITECTURES=70`, `STRATA_GEOMETRY=q4_lite`, `STRATA_WINDOW_MAX_T=16`) и
  `strata-vision`.
- **Содержание находок:** максимум эффекта — shadow-драфтер (JSON 216,4 tok/s: +58% к
  официальному DFlash2, +20% к MTP4), `int8 KV + --kv-resident 20480` (1M 77,9 tok/s;
  512K 103,3), `--prefill auto:8192`, suffix lookup с `--lookup-chain 0` (+55–59% copy-heavy),
  conversation cache 16384/8/8 и Dec-7 MTP-голова для альтернативного MTP4-маршрута.
  Вредно: `--prefill-head-alias`, `--lookup-chain 4`, fp16/4096 KV, q4_0 KV на длинном
  контексте, `--batch-mtp` с DFlash2, `--draft-conf 0.7` (сервер ставит 0.5). Отмечено, что
  `QWEN4_SUFFIX_*`/`QWEN4_DRAFT_BUCKETS` в текущих исходниках/бинарнике alesha-main инертны, а
  DFlash2 на sm_70 использует fallback attention без tensor cores и требует проверки.
- **Гипотезы V100 (не замеры):** 4×V100 суммарно 64–128 ГБ VRAM → все 10 240 экспертов в VRAM,
  больший `--kv-resident`, отказ от `--mmap-experts`/RAM-арена на 512 ГБ, большие conversation
  cache/parallel, `auto:16384/32768` chunk, sm_70-переключатели (`STRATA_Q8_INPLACE`,
  `STRATA_PF_WMMA`, `STRATA_FUSE_DECODE`, ...), сравнение 1/2/3/4 карт и auto/manual split,
  а также A/B DFlash2+shadow против MTP4 на цели.
- **Проверка:** это инструкция; на V100 ничего не запускалось, `llama-swap`/`srv-test` не
  менялись. После выполнения замеры и решение по профилю внести сюда же с датой и evidence в
  `D:/AI/evidence/benchmark-models/SWIFTQWEN4/20261216-v1004x-*`.
