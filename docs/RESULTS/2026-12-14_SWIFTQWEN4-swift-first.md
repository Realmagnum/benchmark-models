# SWIFTQWEN4 — Swift-Qwen4-35B-A3B против базы на RTX 4060 Ti

Статус: **matched A/B выполнен** (2026-12-14). Обе модели — GSQ-RCO IQ3_XXS, один движок
Strata 0.2.30 / q4-lite 0.1.79, один pack-профиль, одна PLE и **один внешний MTP-рантайм
из обновлённой головы Qwen от 7 декабря**.

## MTP-голова: аудит и обновление

Новая голова Qwen `e45bb952` (7 Dec 2026), Unsloth `MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf` =
2 006 805 984 B, SHA-256 `09ee7bbe…d660d7cf6` (старый файл — 1 913,8 МБ).

| Артефакт | Было | Стало |
|---|---|---|
| ISTA IQ3_XXS shard 1 | новая (SHA = `new_sha256` из `mtp-patch-20261207.json`) | без изменений |
| Swift IQ3_XXS shard 1 | **новая** — 30/30 тензоров `blk.40` байт-в-байт равны патчу 20261207 | без изменений |
| Внешний `MTP/mtp-…-Q8_0.gguf` | старая (04.12) | скачан новый, SHA совпал; из него собран `D:/AI/models/qwen4-mtp-dec7/rt-q4_0` |
| Strata IQ4 профили | старый `MTP/rt-q4_0` | переведены на новый rt |
| llama.cpp IQ2 профиль | старая встроенная голова UD-IQ2_XXS | `graft_mtp.py`: MTP заменён на новый, SHA `a3279790…` |
| UD-IQ4_XS shard 1 | старая | `graft_mtp.py`: MTP заменён, SHA `9ac1d6d2…` (trunk40 и pack не затронуты) |

Проверка головы — `experiments/SWIFTQWEN4/check_mtp_head.py`: сравнивает `blk.40.*` файла
с сегментами `mtp-patch-20261207.bin` по именам тензоров.

## Скорость по проходам (движковые логи, не клиентские суммы)

| Модель | Prompt | Prefill | Decode | Проходов | Wall |
|---|---:|---:|---:|---:|---:|
| Swift | 52 785 | 3 330 | 105,2 | 1 | 20,7 с |
| Base | 52 785 | 3 321 | 109,5 | 1 | 20,7 с |
| Swift | 109 813 | 3 176 | 106,0 | 1 (665, stop) | 41,1 с |
| Base | 109 813 | 3 174 + 3 176 | 107,9 + 104,9 | 2 (512 + 471) | 78,8 с |
| Swift | 161 392 | 2 970 | 99,6 | 1 (718, stop) | 61,8 с |
| Swift | 208 387 | 2 911 | 98,9 | 2 (512 + 494) | 153,8 с |
| Base | 247 531 | 2 789 + 2 818 | 88,1 + 103,3 | 2 (512 + 494) | 187,9 с |
| **Swift** | **247 531** | **2 791** | **91,2** | **1 (598, stop)** | **97,1 с** |

Клиентский `prompt_per_second` у двухпроходных запросов занижен вдвое (сервер суммирует оба
prefill). Сами проходы у Swift и базы одинаковы: prefill ~2,8–3,2K tok/s, decode ~90–110 tok/s.

### Аудит строки 208 387 (артефакт `prompt_per_second`)

Сырой лог `20261214-swift-ladder/256k-clean`:

- `engine.log`, проход 1: `prompt 208387 tokens = 0 reused + 208387 read in 71589 ms (2910.9 tok/s)`, 512 generated (98,9 tok/s), drafts 217/299.
- `engine.log`, проход 2: `prompt 208917 tokens = 0 reused + 208917 read in 71902 ms (2905.6 tok/s)`, 494 generated (100,5 tok/s), drafts 213/307.
- `events.sse`/`result.json`: `prompt_n = 208387`, `prompt_ms = 143490.9`, `prompt_per_second = 1452.3`, `cache_n = 0`, `cached_tokens = 0`.

Расчёт: `208387 / 143.4909 = 1452.3` — числитель взят из первого прохода, знаменатель — сумма
`71589 + 71902 = 143491` мс обоих. Реальная скорость чтения: 2 910,9 tok/s (проход 1) и
2 905,6 tok/s (проход 2); всего прочитано 208 387 + 208 917 = 417 304 токена, из кэша 0,
средняя 2 908,2 tok/s. TTFT 71,8 с относится только к первому проходу (71,589 с + ~0,2 с).
Wall 153,8 с = 71,6 (prefill 1) + 5,2 (512 decode) + 71,9 (повторный prefill 208 917) + 4,9
(494 decode) + накладные. Просадки prefill на 208K не было; строка 1 452 tok/s — ошибка учёта,
а не скорости. У базы на 110K/247K тот же артефакт: клиентские 1 584,5 и 1 400,3 tok/s при
движковых 3 174/3 176 и 2 789/2 818 tok/s.

**Практическая разница:** при `effort=high` база на 110K и 247K исчерпала thinking-бюджет
(ровно 512 токенов) и сервер делал второй проход с дописыванием reasoning — полный повторный
prefill. Swift на тех же промптах уложился в один проход и ответил за 97 с против 188 с.

## MTP (Swift, 128K, prompt 52 785)

| Spec | Prefill | Decode | Drafts |
|---:|---:|---:|---:|
| 2 | 3 319 | 103,4 | 216/299 |
| **3** | 3 317 | **109,0** | 276/409 |
| 4 | 3 314 | 107,2 | 263/442 |

На 247K `spec 3` дал **96,1 tok/s** против 91,2 у `spec 2` (401/626 драфтов). `spec 3` — лучший
баланс с обновлённой головой; без спекуляции нативный IQ-пак не запускается (`--spec >= 2`).

## Качество (6 exact-answer задач)

| Модель | Effort | Passed | Reasoning tok | Wall |
|---|---|---:|---:|---:|
| **Swift** | low | **5/6** | **608** | **7,4 с** |
| **Swift** | xhigh | **5/6** | **1 337** | **12,1 с** |
| Base | low | 4/6 | 1 496 | 16,6 с |
| Base | xhigh | 5/6 | 1 820 | 145,1 с |

Обе ошиблись на r6 (ГиБ→минуты); Swift лучше на r3. Base на `xhigh` в двух запросах ушёл в
длинный второй проход (r2 — 40 с на 185 токенов), отсюда 145 с.


Примечание по качеству: единственная ошибка Swift на обоих effort — r6-bytes (перевод ГиБ→биты).
Swift забыл множитель 8 бит/байт (xhigh: 3*2^30 «бит» → 4,47 мин → 5; low: взял 1 ГиБ и 2^31 бит →
3), тогда как верно 3*2^33 бит / 12e6 = 2147 с = 35,8 мин. Задача к тому же неоднозначна по
округлению: «целых минут» можно читать как floor (35, наш ключ) или ceil (36, ответ базы).
Правильнее считать оба ответа 35/36 верными при верной конверсии; Swift не прошёл по существу.
## Vision и инструменты (Swift)

- Vision (CPU, mmproj F16): «слева красный квадрат, справа синий круг» — верно.
- Tool call: `calculator({"expression":"17+25"})`, `finish_reason=tool_calls`.


## Контекст 1M: KV streaming и форматы KV

Метаданные Qwen4: qwen4exp.context_length = 1048576 (1M). Ограничение 256K было нашим
выбором под 16 ГиБ VRAM: INT8 KV на 1M занимает 10,56 ГиБ и не помещается вместе с экспертами.
Движок 0.1.79 умеет --kv-resident N (N ячеек слоя в VRAM, остальное K/V в pinned RAM) и
форматы q4_0/k8v4/int8. Swift IQ3_XXS, MTP4, prefill auto:8192:

| Конфигурация | Prompt | Prefill | Decode | TTFT | Пик VRAM | KV |
|---|---:|---:|---:|---:|---:|---|
| 512K, KV q4_0 в VRAM | 474 647 | 2 174,8 | 90,8 | 218,9 с | 14 149 МиБ | 3,0 ГиБ VRAM |
| **512K, KV int8 streaming (20480)** | 474 647 | 2 286,8 | **103,3** | 208,2 с | 14 147 МиБ | 5,16 ГиБ pinned RAM |
| 1M, KV q4_0 в VRAM | 902 114 | 1 597,2 | 59,2 | 565,8 с | 14 783 МиБ | 6,0 ГиБ VRAM |
| **1M, KV int8 streaming (20480)** | 902 114 | 1 727,9 | **77,9** | 523,1 с | 14 153 МиБ | 10,31 ГиБ pinned RAM |

Streaming не только вмещает 1M, но и быстрее: освобождённая VRAM уходит resident-экспертам
(8439 из 10240), а K/V читается из pinned RAM. Ответ на 902K содержит верные факты про _same.
Маршрут llama-swap qwen4-35b-a3b*swift-iq3-xxs-mtp4-1slot*1m переведён на 1M/int8/streaming.
Тот же механизм применим к IQ4-профилям (не тестировался на 1M).

## Вывод

- Максимальный подтверждённый контекст: **902 114 токенов** (1M-профиль, int8 KV streaming) с ответом; 512K — 103,3 tok/s decode, 1M — 77,9 tok/s; без streaming 247K — 91–102 tok/s.
- Максимальная скорость на длинном контексте: **~2,8K tok/s prefill и 91–96 tok/s decode**,
  пик VRAM **14,1 ГиБ**.
- Максимальное качество на доступном наборе: Swift 5/6 при low и xhigh, меньше reasoning-токенов,
  заметно меньше wall-clock; база 5/6 только на xhigh и с двумя проходами.
- Лучший профиль: Swift IQ3_XXS, `--spec 3`, `--prefill auto:8192`, INT8 KV, PLE в RAM.

Ограничения: один прогон на точку; retrieval-промпт синтетический; качество — короткий exact-answer
набор без исполнения кода; сравнение с IQ4_XS — конфигурации целиком.

Evidence: `D:/AI/evidence/benchmark-models/SWIFTQWEN4/20261214-*`, аудит головы —
`D:/AI/evidence/benchmark-models/SWIFTQWEN4/mtp-audit.md`.

## Повторные тесты после замены MTP-головы (старая → новая)

| Конфигурация | Decode, tok/s | Драфты |
|---|---:|---:|
| llama.cpp IQ2, 73K, ub512 | 36,5 → **43,3** (+18,6%) | 290/877 → 331/718 |
| llama.cpp IQ2, 73K, ub1024 | 34,2 → **38,1** (+11,4%) | 271/954 → 303/825 |
| Strata IQ4 MTP2, 188K | 103,4 → 104,8 (+1,4%) | 525/577 → 463/515 |
| Strata IQ4 MTP4, 188K | 93,8 → **119,1** (+27,0%) | 497/606 → 585/712 |
| Strata IQ4 MTP2, 247K | 89,5 → 91,3 (+2,0%) | 487/612 → 511/606 |
| Strata IQ4 MTP4, 247K | 87,9 → **98,4** (+11,9%) | 538/785 → 661/949 |

Swift уже был на новой голове; смена внешнего rt ничего не изменила (spec2 53K: 103,8 → 103,4).
На 247K у Swift: spec2 91,2, spec3 96,1, **spec4 101,6** — широкое окно выигрывает.

Вывод: новая голова заметно помогает только там, где принимаются 2-й и 3-й драфты
(spec 3–4); MTP2 почти не меняется. Для 256K рекомендуется --spec 4, для llama.cpp длинных
промптов — -ub 1024 (TTFT 200 → 92 с на 73K ценой ~2 с decode).

Журнал изменений стенда: [CHANGELOG.md](../../CHANGELOG.md).

## SuperLogic DFlash2-сборка Swift (IQ3_XXS)

Trunk40 SuperLogic байт-в-байт совпал с нашим (SHA-256 14366e76…), поэтому скачивались только
DFlash2-голова (222,7 МБ) и expert profile; PLE — наш shard 2. Движок 0.1.79, drafting=dflash2,
spec 6, suffix/lookup chain, --draft-conf 0.5, fp16 KV resident 4096, expert cache 7000.

| Задача | Swift MTP4 | Swift DFlash2 |
|---|---:|---:|
| JSON, 60 объектов | 173,2 tok/s (1047/1097) | **205,4 tok/s** (1122/1339) |
| Проза 56K | **105,2** | 88,7 |
| Retrieval 247K | **101,6** | 86,1 |
| Prefill 56K / 247K | 3 330 / 2 794 | 1 929 / 1 757 |
| Пик VRAM | 14 143 МиБ | 13 033 МиБ |

DFlash2 выигрывает на структурированном выводе (+18,6%) и проигрывает на прозе/длинном контексте
(~-16…-18%) из-за более короткого окна и chunk 2048. Оба маршрута добавлены в llama-swap:
MTP4 — по умолчанию, DFlash2 — для кода/JSON. Качество одинаковое (спекуляция проверяется моделью).
## DFlash2 + prompt lookup (copy-heavy code edit, 2026-12-15)

Задача: файл scripts/mirai_validation_quality.py (328 строк) с одной изменённой строкой, вывести
целиком; 4 739 выходных токенов, все ответы корректны. Профили: DFlash2 — suffix 4 / lookup-max-t 16,
MTP4 — дефолтный suffix 3 / lookup 12.

| Конфигурация | Decode tok/s | Total | Drafts | Suffix drafts |
|---|---:|---:|---:|---:|
| DFlash2, lookup off | 174,1 | 33,6 с | 3440/4310 | — |
| **DFlash2, suffix only** | **276,7** | **21,1 с** | 4384/4502 | 4220/4289 (291 окно) |
| DFlash2, suffix + chain 4 | 232,3 | 24,3 с | 3921/4139 | 3513/3571 + chain 80/81 |
| MTP4, lookup on | 244,2 | 21,4 с | 4310/4355 | 4189/4232 |
| MTP4, lookup off | 174,4 | 29,1 с | 3550/3563 | — |

Выводы: suffix-lookup даёт **+59% DFlash2** (174 → 277) и **+40% MTP** на копирующем выводе;
--lookup-chain 4 поверх DFlash2 **вредит** (276,7 → 232,3): перестраивает окна и снижает
принятие suffix-драфтов. В DFlash2-маршруте llama-swap --lookup-chain выставлен в 0,
suffix 4 и lookup-max-t 16 сохранены. На прозе lookup почти не срабатывает (см. логи 247K:
11–26 принятых suffix-драфтов), выигрыш там даёт только MTP/DFlash2-голова.

## Две параллельные сессии (--parallel 2) и переиспользование кэша (2026-12-15)

Профиль: Swift IQ3_XXS, MTP4 spec4, max-context 131072 на слот, int8 KV streaming 20480,
conversation cache 8192 MiB, prompt-cache 4. Оба запроса отправлены одновременно (barrier).

| Фаза | Сессия | Prompt | Cached | TTFT | Total |
|---|---|---:|---:|---:|---:|
| 1 холодная | A | 52 811 | 0 | 16,6 с | 23,1 с |
| 1 холодная | B (тот же документ, другой вопрос) | 52 810 | 49 152 | 18,9 с | 21,8 с |
| 2 тёплая follow-up | A | 53 035 | **53 011** | **1,83 с** | 3,06 с |
| 2 тёплая follow-up | B | 52 970 | **52 946** | **0,85 с** | 3,06 с |

Логи: conversation cache: restored 53011 tokens (live) in 66.3 ms, atch: 139 windows,
avg 1.98 rows — оба слота реально декодировали одновременно. На тёплом ходе prefill — только
новые 24 токена, TTFT упал в 9–20 раз. Парк одной беседы 53K занимает ~1,0 ГБ RAM
(в бюджете 8 ГиБ помещается несколько).

## Copy-heavy на 512K (2026-12-15)

Prompt 473 434 токена (документ ~1,3 млн символов + скрипт в конце), вывод 4 722–4 739 токенов.

| Конфигурация | Prefill | Decode | Total | Примечание |
|---|---:|---:|---:|---|
| DFlash2, lookup off | 1 576 | 122,6 | 339,7 с | — |
| DFlash2 suffix, fp16 KV resident 4096 | 1 567 | 190,8 | 327,5 с | OVERFLOW: 11,3 ГиБ из RAM |
| DFlash2 suffix, int8 KV resident 20480 | 2 104 | **194,9** | 249,9 с | suffix 4232/4279 |
| MTP4, int8 streaming 20480 | **2 278** | 180,9 | **234,7 с** | suffix 4170/4202 |

На 512K MTP выигрывает по суммарному времени (быстрее prefill), DFlash2 — по decode.
Suffix lookup снова даёт +55–59% decode на копирующем выводе; --lookup-chain остаётся выключен.

## Агентские/кодовые задачи и фичи alesha-pro main (2026-12-15)

| Конфигурация | code-edit (TG / total) | json-write (TG / total) | diff-edit (TG / total) |
|---|---|---|---|
| 0.1.79 MTP4 | 249,2 / 20,9 с | 180,0 / 36,8 с | 147,8 / 3,1 с |
| 0.1.79 DFlash2 suffix | 281,2 / 22,5 с | 136,5 / 49,6 с | 144,1 / 3,9 с |
| 0.1.79 DFlash2 chain4 | 281,2 / 20,1 с | 142,9 / 47,5 с | 136,1 / 3,5 с |
| **alesha main DFlash2 (shadow JSON/diff)** | **301,7 / 21,1 с** | **216,4 / 32,0 с** | **151,5 / 3,6 с** |
| alesha main MTP4 + prefill-head-alias | 221,4 / 36,3 с | 212,1 / 37,5 с | 154,0 / 7,4 с |

Shadow JSON drafter в alesha даёт **+58% decode на JSON write_file** (216,4 против 136,5; драфты
5276/7132 против 4174/7974) и +7% на code-edit. --prefill-head-alias (требует --short-read 0)
на 4060 Ti вреден: prefill 324–862 tok/s вместо 2400–2700 на коротких промптах, а на 247K — 1237
против 2874 tok/s (TTFT 200,6 против 86,6 с). Не включать.
--lookup-chain 4 на исправленном int8/resident-профиле на агенте не вредит: JSON +4,7% TG,
diff −11% total, code-edit паритет (ранее −16% было на fp16/resident 4096 с OVERFLOW).

## Одновременная генерация на двух слотах и RAM-кэш (2026-12-15)

### Лучший setup: alesha main + DFlash2 + shadow, два слота (2026-12-15)

Профиль `profiles/dflash2/alesha-dflash2-par2.json`: движок alesha-pro main (сборка sm_89),
Swift IQ3_XXS, DFlash2 pack q4_0-sel4 + shadow JSON/diff drafter (SuffixDrafter v5), int8 KV
streaming `--kv-resident 20480`, expert-cache 7000 per-layer, suffix 4, `--lookup-chain 0`,
`--spec 6 --draft-conf 0.7`, parallel 2, max-context 262144 на слот, conversation cache 8192 MiB
/ 4 слота, prompt-cache 4. Два разных документа (A — TANGERINE-4820, 54 438 ток. промпта;
B — VERMILLION-7391, 40 518 ток.), одновременная генерация JSON (1 757 и 1 582 ток.),
оба ответа — валидные JSON-массивы (110 и 100 объектов), `finish_reason=stop`.

**Суммарная скорость двух слотов (по `strata batch` из `engine.log`):**

| Режим | Окна batch | Строк/окно | мс/окно | Суммарно tok/s | На слот tok/s | Wall |
|---|---:|---:|---:|---:|---:|---:|
| без `--batch-mtp` | 564 | 5,18 | 41,87 | **~123,7** | ~61,9 | 70,7 с |
| с `--batch-mtp` | 567 | 5,16 | 41,80 | ~123,4 | ~61,7 | 68,9 с |

Суммарная скорость = `avg rows/window / (ms/window)`, на слот — половина общего окна.
`--batch-mtp` на alesha + DFlash2 + shadow прироста не дал (123,4 против 123,7 tok/s;
по wall — 68,9 против 70,7 с, разница в пределах одного прогона).

**Скорость каждого слота (клиентские тайминги сервера, одновременный запуск):**

| Режим | Слот | Prompt | Comp | TTFT | Total | Decode client tok/s* | Драфты принято |
|---|---|---:|---:|---:|---:|---:|---:|
| без `--batch-mtp` | A | 54 438 | 1 757 | 52,235 с | 70,69 с | 102,4 | 214 / 433 |
| без `--batch-mtp` | B | 40 518 | 1 582 | 18,652 с | 66,18 с | 33,5 | 1 017 / 1 374 |
| с `--batch-mtp` | A | 54 438 | 1 756 | 50,487 с | 68,84 с | 101,9 | 208 / 429 |
| с `--batch-mtp` | B | 40 518 | 1 582 | 17,075 с | 64,42 с | 33,6 | 1 014 / 1 376 |

\* `predicted_per_second` слота из ответа сервера; B декодирует, пока A ещё делает prefill, поэтому
его wall-rate ниже и значения слотов нельзя складывать. Истинная суммарная скорость одновременного
батча — в таблице выше (~124 tok/s, ~62 tok/s на слот в общем окне). Лог также фиксирует
`MTP proposals accepted 1917 of 1007 slot-windows (190,4%)` без `--batch-mtp` и `1913 of 1014 (188,7%)` с ним.

**RAM-кэш: park → restore (те же два слота, возврат к A, затем к B):**

| Режим | Сессия | Park в RAM | Restore cached | TTFT | Ответ |
|---|---|---|---:|---:|---|
| без `--batch-mtp` | A | 54 438 ток. · 378,6 мс · 976 298 996 B | 56 194 cached + 27 read | **0,234 с** | TANGERINE-4820 |
| без `--batch-mtp` | B | 40 519 ток. · 279,8 мс · 744 998 856 B | 42 099 cached + 27 read | **1,133 с** | VERMILLION-7391 |
| с `--batch-mtp` | A | 54 438 ток. · 353,7 мс | 56 193 cached + 27 read | **0,272 с** | TANGERINE-4820 |
| с `--batch-mtp` | B | 40 519 ток. · 240,3 мс | 42 099 cached + 27 read | **0,876 с** | VERMILLION-7391 |

Park двух сессий: `parked=2 bytes=1 721 297 852 evictions=0` (A snapshot 976 298 996 B,
B 744 998 856 B). После follow-up A старый снапшот заменён: `dropped 1 superseded copy`,
повторный park 56 229 ток. за 320,6 мс (без `--batch-mtp`) / 56 228 за 292,9 мс. Обе сессии
изолированы: A видит только TANGERINE-4820, B — только VERMILLION-7391, кэш восстановлен верно.

**Сравнение с официальным 0.1.79 MTP4 на двух слотах:**

| Setup (parallel 2, одновременный JSON ~1,6–1,8K токенов) | Суммарно tok/s | На слот tok/s | Wall |
|---|---:|---:|---:|
| 0.1.79 MTP4 spec4, без `--batch-mtp` | ~114 | ~57 | — |
| 0.1.79 MTP4 spec4, `--batch-mtp` | **~130,5** | **~65** | — |
| alesha main DFlash2 + shadow, без `--batch-mtp` | ~123,7 | ~61,9 | 70,7 с |
| alesha main DFlash2 + shadow, с `--batch-mtp` | ~123,4 | ~61,7 | 68,9 с |

Официальный MTP4 с `--batch-mtp` немного быстрее суммарно на двух слотах (+5,5% к alesha+shadow),
но на одном агенте shadow-драфтер alesha даёт 216,4 tok/s на JSON write_file против 180,0 у MTP4
(+20%) и 301,7 на code-edit. Для одиночной агентской работы лучше alesha + DFlash2 + shadow;
для двух одновременных длинных JSON-сессий оба варианта дают ~124–131 tok/s суммарно.
Evidence: `D:/AI/evidence/benchmark-models/SWIFTQWEN4/20261215-parallel2-alesha-dflash2/`,
`20261215-parallel2-alesha-dflash2-batchmtp/`.

### Официальный 0.1.79 MTP4: два слота и RAM-кэш

Профиль: Swift IQ3_XXS, MTP4 spec4, max-context 131072 на слот, int8 streaming 20480, parallel 2.
Два разных документа (коды TANGERINE-4820 и VERMILLION-7391), одновременная генерация JSON.

| Режим | Batch-строки/окно | мс/окно | Суммарно tok/s | Драфты |
|---|---:|---:|---:|---|
| без --batch-mtp | 1,85 | 16,18 | ~114 (~57 на слот) | A 0/0, B 82/104 |
| **--batch-mtp** | **3,27** | 25,06 | **~130,5 (~65 на слот)** | A 618/632, B 770/793 |

Кэш бесед: park 54 439 ток. → 1,03 ГБ RAM (334 мс), 40 518 → 0,79 ГБ (247 мс). Возврат к A —
56 170 reused + 27 read, TTFT 0,84 с, ответ TANGERINE-4820; к B — restored 42 106 ток. за 56,3 мс,
TTFT 0,58 с, ответ VERMILLION-7391. С --batch-mtp возврат A — 56 305 cached, TTFT 0,166 с.
Эвикция (2 слота кэша, 3 сессии): evictions=1, A вытеснена; с prompt-cache 4 её вернул checkpoint
pool (TTFT 0,67 с), с prompt-cache 0 — cached 0, TTFT 17,1 с, ответ всё равно верный.

## 1M-варианты профилей и аудит MTP-головы (2026-12-15)

Причина: ограничение 256K в DFlash2-профилях было наследием fp16/4096 конфигурации под 8 ГиБ;
после перехода на int8 KV + `--kv-resident 20480` DFlash2 уже проверен на 512K (copy-heavy:
194,9 tok/s decode, 249,9 с total) и использует тот же механизм KV streaming, что и 1M MTP4.
Добавлены 1M-варианты (max-context 1048576, тот же int8/20480, кэш 16384 MiB / 8 слотов,
prompt-cache 8) — существующие 256K-профили оставлены.

| Маршрут llama-swap | Профиль | Движок / слоты | Смоук (56 prompt → 5 ток., «3555») | Примечание |
|---|---|---|---:|---|
| `qwen4-35b-a3b*swift-iq3-xxs-dflash2-1slot*1m` | `profiles/swift-qwen4-dflash2-1m.json` | 0.1.79, parallel 1 | 0,63 с TTFT, 0,74 с total, GPU peak 14 221 MiB | 512K-замер 194,9 tok/s; 1M — короткий смоук |
| `qwen4-35b-a3b*swift-iq3-xxs-dflash2-shadow-1slot*1m` | `profiles/swift-qwen4-dflash2-shadow-1slot-1m.json` | alesha main, parallel 1 | 0,725 с TTFT, 0,83 с total, GPU peak 14 343 MiB | лучший одиночный агент: 216,4 JSON / 301,7 code |
| `qwen4-35b-a3b*swift-iq3-xxs-dflash2-shadow-2slot*1m` | `profiles/swift-qwen4-dflash2-shadow-2slot-1m.json` | alesha main, parallel 2 | 4,519 с TTFT, 4,85 с total, GPU peak 14 889 MiB | движок резервирует 10,31 ГиБ pinned RAM на слот (20,6 ГиБ на 2); предупреждение о запасе RAM на 64 ГиБ хосте |
| `qwen4-35b-a3b*swift-iq3-xxs-mtp4-2slot*1m` | `profiles/swift-qwen4-iq3-xxs-mtp4-2slot-1m.json` | 0.1.79, parallel 2, `--batch-mtp`, MTP4 Dec-7 | 11,665 с TTFT, 14,10 с total, GPU peak 14 081 MiB | два слота с `--batch-mtp`: +14% суммарно в 2-slot тесте (114 → 130,5 tok/s); тоже предупреждение о RAM |

Смоук-прогоны: `D:/AI/evidence/benchmark-models/SWIFTQWEN4/20261215-1m-smoke-*`; все четыре
профиля стартовали, `/health` показал `context 1048576`, ответ `3555`, `finish_reason=stop`.
Ограничение: это только startup/короткий ответ; длинный 1M NIAH для DFlash2/shadow ещё не
прогонялся (подтверждённый 1M retrieval 902 114 ток. — у официального MTP4-профиля).
Движок для 2-slot 1M профилей логирует предупреждение о нехватке запаса RAM (2×10,31 ГиБ pinned
KV + 16 ГиБ бюджета кэша); для одного длинного сеанса предпочтителен 1slot-вариант.

**Аудит MTP-головы в рабочих профилях llama-swap:**

| Профиль / маршрут | Голова 7 Dec внесена? | Аргументы | Повторный тест после замены |
|---|---|---|---|
| IQ4 Strata MTP4 | да, `--mtp D:/AI/models/qwen4-mtp-dec7/rt-q4_0` | `--mtp-q4 all --spec 4 --prefill auto:8192` | 188K 93,8 → **119,1**; 247K 87,9 → **98,4** tok/s |
| IQ4 Strata MTP2 | да, тот же `rt-q4_0` | `--mtp-q4 all --spec 2 --prefill auto:8192` | 188K 103,4 → 104,8; 247K 89,5 → 91,3 tok/s |
| llama.cpp IQ2 MTP4 | да, `graft_mtp.py` в shard 1 (SHA `a3279790…`), файл на месте | `--spec-type draft-mtp --spec-draft-n-max 4 -b 2048 -ub 1024` | 73K: ub512 36,5 → 43,3; ub1024 34,2 → 38,1 tok/s |
| Swift MTP4 (1M и новый 2slot 1M) | да, `--mtp .../rt-q4_0 --mtp-q4 all --spec 4` | MTP4 Dec-7, int8/20480, 2slot + `--batch-mtp` | Swift уже был на новой голове; 247K spec2 91,2 → spec3 96,1 → spec4 101,6 |
| DFlash2 / DFlash2 + shadow | MTP-голова не используется: DFlash2 заменяет MTP | `--draft dflash2`, suffix 4, lookup-chain 0; shadow в alesha | DFlash2/shadow — без изменений, 1M-варианты добавлены отдельно |

Описания IQ4-маршрутов в `config.yaml` обновлены (указана голова Dec-7 и замеры после замены);
все 4 новых 1M-маршрута добавлены в GPU-routing group.

## Аудит Qwen4-профилей llama-swap против находок сессии (2026-12-15)

Проверены все 11 активных Qwen4-маршрутов (Swift, IQ4 Strata, llama.cpp IQ2) — что уже
соответствует находкам, а что можно улучшить:

| Маршрут / профиль | Текущее состояние | Сопоставление с находками | Действие |
|---|---|---|---|
| Swift MTP4 1slot 1M | 1M, int8/20480, prefill auto:8192, spec 4, MTP4 Dec-7, cache 16384/8/8, expert-cache auto, PLE RAM | совпадает с лучшим длинным профилем (77,9 tok/s @902K, 103,3 @512K) | без изменений |
| Swift MTP4 2slot 1M | parallel 2 + `--batch-mtp`, 1M, int8/20480, cache 16384/8/8 | +14% суммарно на 2 JSON (114 → 130,5 tok/s); память 2×10,31 ГиБ pinned | добавлен ранее; warning RAM задокументирован |
| Swift DFlash2 1slot 256K / 1M | int8/20480, suffix 4, lookup-chain 0, max-t 16, spec 6, cache 16384/8/8 | 256K — лёгкий вариант; 1M добавлен; 512K copy-heavy 194,9 tok/s decode | 1M добавлен; 256K оставлен |
| Swift DFlash2 + shadow 2slot 256K, 1slot/2slot 1M | alesha main, DFlash2 + shadow, suffix 4, chain 0, cache 16384/8/8 | лучший одиночный агент 216,4 JSON / 301,7 code; 2 слота ~123,7 tok/s; `--batch-mtp` не помогает | 1M 1slot/2slot добавлены; 256K оставлен |
| IQ4 Strata MTP4 1slot 256K | MTP4 Dec-7, spec 4, prefill auto:8192, int8 KV, **cache был 0** | новый хед: 119,1 @188K / 98,4 @247K; RAM-кэш даёт TTFT 0,2–1,1 с | **включён cache 16384 MiB / 8 slots / prompt-cache 8** |
| IQ4 Strata MTP4 1slot 1M | новый отдельный профиль `profiles/qwen4-iq4-strata-mtp4-1m.json` | тот же KV streaming 20480, что Swift 1M; smoke: ответ 3555, TTFT 0,426 с, GPU peak 14 155 МиБ, KV 10,31 ГиБ pinned | **добавлен** (1M retrieval ещё не гонялся) |
| IQ4 Strata MTP2 1slot 256K | MTP2 Dec-7, spec 2, cache был 0 | после новой головы MTP4 быстрее на обоих замерах (119,1/98,4 против 104,8/91,3) | **включён cache 16384/8/8**; оставлен как comparison, 1M-MTP2 не добавлялся |
| llama.cpp IQ2 MTP4 256K | graft Dec-7 shard 1, Q8 KV, cache 6144 МиБ, `-b 2048 -ub 1024`, CPU vision | ub1024: prefill 792 tok/s, TTFT 92 с на 73K (было 200 с); ub512: decode 43,3 vs 38,1, но TTFT 200 с | уже обновлён; `-ub 512` — только как отдельный short-вариант при желании, не заменяет текущий |
| Swift 256K (файл без маршрута) | старый профиль без cache/slots | не участвует в `/v1/models` | оставлен как исторический, на маршруты не влияет |

Прочие параметры, проверенные в сессии: `--prefill auto:8192` на всех Qwen4 Strata-профилях уже
стоит (ускоряет prefill без роста VRAM); `--lookup-chain 4` поверх DFlash2 вреден, везде 0;
suffix 4 + lookup-max-t 16 включены в DFlash2/shadow; `--prefill-head-alias` на 4060 Ti вреден
(prefill 1237 против 2874 tok/s на 247K) и нигде не включён; `--kv-resident 20480` — рабочий
минимум для streaming; `--batch-mtp` оправдан только для parallel 2 (у DFlash2 прироста нет);
`--conversation-cache-slots 8` / 16384 MiB / prompt-cache 8 включены на всех Swift/DFlash2/shadow,
теперь и на IQ4. Во всех DFlash2-профилях `--draft-conf 0.7` фактически перекрывается сервером
на `0.5` (в логе `engine started` — `--draft-conf 0.5`), т.е. реально измерялся 0,5.
Добавленный IQ4 MTP4 1M проверен коротким смоуком (`20261215-iq4-mtp4-1m-smoke`); как и у
Swift 1M, движок пишет предупреждение о trained context 262144 без rope scaling — длинный
1M retrieval для IQ4 ещё не измерялся.
