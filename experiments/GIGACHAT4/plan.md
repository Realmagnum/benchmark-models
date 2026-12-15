# GIGACHAT4 — GigaChat 4 37B-A4B на RTX 4060 Ti: движок, MTP и предел контекста

Статус: **running** (начат 2026-11-28, обновлён 2026-12-09). Отдельный эксперимент, не ORBITLM. Общая методика: [METHODOLOGY](../../docs/METHODOLOGY.md), [регламент](../../docs/SRVTEST_GUIDE.md), [RIG](../../docs/RIG.md), [workflow](../../docs/EXPERIMENT_WORKFLOW.md). Manifest: [manifest.yaml](manifest.yaml).

## Что изменилось в движке с 28 ноября

Апстрим RustingStrata ушёл вперёд: наш исходный коммит `e2d6e67` больше не актуален. Используем **готовый бинарник v1.8.0** (выпущен 08.12.2026, SHA256 `253c4934…26444`), проверенный на хосте: `rustingstrata 1.8.0`. Tag `v1.8.1` существует (`f4925c75`), но бинарника для него нет — в нём в основном TurboQuant и `--chunk dynamic`, для этого эксперимента не критично.

Существенные для нас правки после `e2d6e67`:
- `--mtp 1` теперь работает **в RustingStrata** с MTP-слоем файла (раньше заявлялось, что не работает); MTP требует GPU и без grammar;
- thinking приходит в `reasoning_content`, а не внутри `content`; работают `stop` (PR #163, 30.11);
- `serve` делает один не учитываемый в замерах 512-токеновый warm-up при загрузке (10–17 с из холодного page cache); с `STRATA_WARMUP=0` первый запрос префиллится при ~33 tok/s вместо 180–231;
- резервирование VRAM под MLA K/V и `--vram-margin` применяется к GigaChat 4 (правка `7f6738f`, Dec 3): без неё на 12 ГБ long prompt падал с ~450 до ~40 tok/s;
- per-layer CPU share и prefetch целых экспертов для чанка (`35384bf`), три VRAM-слота для стриминга пропущенных экспертов (`bb74cf1`), параллельный MLA gate (`4210ec5`), переиспользование scratch (`992817c`);
- `STRATA_DS_GPU_FRACTION` по умолчанию 0.95 (0.8 при <8 ГБ свободно), `STRATA_GIGA_CPU_ATTN=1` уводит attention/indexer на CPU.

Опубликованные апстримом замеры (2026-11-29, RTX 3060 12 ГБ / 30 ГБ RAM, **не наш стенд**):

| Промпт | Движок | Prefill, tok/s | Decode, tok/s |
|---|---|---|---|
| 0.7k | RustingStrata | 259.3 | 32.3 |
| 0.7k | RustingStrata `--mtp 1` | 241.0 | 33.3 |
| 0.7k | llama.cpp `0541e50e2`, `--n-cpu-moe 24` | 281.5 | 37.2 |
| 3.5k | RustingStrata | 301.6 | 31.8 |
| 3.5k | RustingStrata `--mtp 1` | 279.3 | 30.3 |
| 3.5k | llama.cpp | 430.5 | 39.9 |

Вывод апстрима: llama.cpp быстрее на этом файле (~9/15 % на 0.7k и ~43/25 % на 3.5k), MTP в пределах шума. Quality: 625/640 совпавших топ-токенов (97.7 %).

## Вопрос и гипотеза

На одной RTX 4060 Ti 16 ГБ / 63.8 ГБ RAM выбрать конфигурацию для GigaChat 4 Q4_K_M, измерить реальный контекст и проверить, окупается ли MTP. Наш стенд лучше референсного (16 ГБ VRAM и RAM, вмещающая всю модель), поэтому основное внимание — индексер и размещение экспертов, а не чтение с диска; проверяем, снимает ли это отставание от llama.cpp. Меняем по одному фактору.

| Вариант | Движок | Спекуляция |
|---|---|---|
| RS | RustingStrata v1.8.0, CUDA | нет |
| RS-MTP | RustingStrata v1.8.0 | `--mtp 1` |
| LL | llama.cpp GigaChat4 branch `0541e50e2` | `--spec-type none` |
| LL-MTP | llama.cpp GigaChat4 branch | `--spec-type draft-mtp --spec-draft-n-max 3` |

## Протокол

1. **Compatibility smoke.** `--ctx 32768` явно (иначе 1 048 576 из GGUF), `STRATA_NVRTC` → `nvrtc64_120_0.dll` из CUDA 12.8, короткий запрос 17×24, greedy. Записать, что warm-up даёт на нашей машине; отдельно с `STRATA_WARMUP=0` измерить холодный первый запрос.
2. **Speed ladder.** Промпты 143 / 512 / 2048 / 8192 / 16384 / 32768, 64 tok, 3 повтора, temp 0, неизменные частоты. TTFT, cold prefill, decode, VRAM/RAM. Замер через `gigachat4_bench.py`, JSONL + `timings`.
3. **Ёмкость.** Две точки `--ctx 8192/32768` → МиБ/токен; реальная загрузка 32K, needle на 50 % и reasoning-probe. `STRATA_DS_PROF=1` разделяет attention/FFN и показывает цену индекера (O(pos)).
4. **Тюнинг.** `STRATA_DS_CHUNK` 256/512/1024/2048/4096; адаптивный CPU share против `STRATA_FIXED_EXPERTS=1`; `--vram-margin 512`; `STRATA_GIGA_CPU_ATTN=1`; `STRATA_NOPREFETCH` для оценки page cache. `STRATA_DS_PIN=1` (page-lock ~21 ГБ) пробуем только после базовых замеров.
5. **Качество и quant-regression.** Сохраняется teacher-forced top-1/KLD против llama.cpp через `STRATA_DS_DUMP` + `tools/parity.py` (русский, код, JSON), если parity-артефакты и процедура доступны. Для сравнения пользовательских Q3+ квантов запускается [`quality_suite.py`](quality_suite.py): фиксированные GSM8K EN и MGSM RU test splits, детерминированная подвыборка, greedy instant-mode, numeric exact match, построчные ответы и Wilson 95% интервалы. Каждая версия кванта запускается с тем же промптом/порядком/лимитом; официальный Q4_K_M — reference. Для разных engines задаётся runtime-specific `--api-style`, чтобы одинаково отключать reasoning. [`compare_quality.py`](compare_quality.py) рассчитывает paired outcomes и exact two-sided McNemar p-value; малые n имеют ограниченную мощность и перекрывающиеся CI не трактуются как равенство.
   - Полные публичные splits скачиваются через HF Dataset Viewer API и блокируются количеством строк и SHA-256 JSONL; исходные наборы и outputs лежат только в `D:\AI\evidence\benchmark-models\GIGACHAT4\<run-id>\`.
   - Перенесённые для офлайн-хоста dataset copies располагаются в `D:\AI\datasets\benchmark-models\GIGACHAT4\quality-suite\`; runtime downloads отключены, если нет явного `--download`.
   - Тесты Python unit-runner локально и в WSL на `srv-test` проходят; это верифицирует harness/scorer, не модельное качество.
   - MGSM RU: полный test (250 примеров). GSM8K EN: 200 примеров из test (1319), отобранные стабильным SHA-256 от suite-id + row index; `--gsm8k-n 0` запускает полный split. Для надёжной разницы между близкими квантами повторить с полным набором и/или несколькими заранее заданными prompts; интервал по отдельному квантовому accuracy не равен paired significance.
   - Скоринг: только последняя строка `Answer: <число>` / `Ответ: <число>`, нормализация запятых-разделителей/десятичного значения и exact numeric match. Нет ответа, malformed output, timeout или truncation считается неуспехом и сохраняется отдельно. Число задач не разрешает тонкий ranking: публиковать per-case парные исходы, accuracy + Wilson CI, а не только общий рейтинг.
   - Не включать Xylolabs 7/7 Answers: карточка не раскрывает семь промптов и checker. Не включать сторонние KL/top-1 процедуры, пока не доступны точные данные и scorer. Tool suite пока отложен: неизвестны полные task assets и scoring code третьих лиц.
   - Tool calling — только в llama.cpp.
6. **Решение.** Раздельные таблицы по движкам; прогноз и чужие замеры не выдавать за наши измерения.

## Артефакты и evidence

- Модель: `D:/AI/models/hf/ai-sage/GigaChat4-37B-A4B-Q4_K_M/GigaChat4-37B-A4B-Q4_K_M.gguf`, 23 253 070 016 байт, SHA-256 `336fd6c4e50494aa24f38efb50bee76a08052e664b691df67bc068eecbf6c80a` (докачка кусками через hf-mirror).
- Движок: `D:/tmp/rustingstrata-v180.exe`, v1.8.0, tag `b53d6db13f42`, бинарник с SHA release asset.
- Raw evidence: `D:/AI/evidence/benchmark-models/GIGACHAT4/<run-id>/` (в Git не попадает).
- Отчёт: `docs/RESULTS/2026-12-09_GIGACHAT4-engine-mtp-context.md`.

## Ограничения

- Лицензия Noncommercial License for individuals 1.0.
- GSM8K (OpenAI, `main` test) и MGSM RU (`juletxara/mgsm`, ru/test) скачиваются из pin-версий, зафиксированных в manifest. Оба артефакта имеют открытые test-ответы; поэтому score — воспроизводимая локальная регрессионная проверка quant, не blind leaderboard estimate.
- RustingStrata: greedy, без tool calls; Vulkan не проверен автором (здесь CUDA).
- Слот llama-swap с Qwen3.8-Flash-Next выгружен с явного разрешения пользователя (PID 13196, 09.12); не восстанавливать без команды.
- На `srv-test` нет DNS/интернета: исходники, модель и бинарник доставляются с других хостов.
