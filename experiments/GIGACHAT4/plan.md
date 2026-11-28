# GIGACHAT4 — GigaChat 4 37B-A4B на RTX 4060 Ti: движок, спекуляция и предел контекста

Статус: **running** (начат 2026-11-28). Эксперимент отдельный от ORBITLM; общая методика — [METHODOLOGY](../../docs/METHODOLOGY.md), [регламент стенда](../../docs/SRVTEST_GUIDE.md), [RIG](../../docs/RIG.md), [workflow](../../docs/EXPERIMENT_WORKFLOW.md). Manifest: [manifest.yaml](manifest.yaml).

## Вопрос

Что даёт на одной RTX 4060 Ti 16 GB (RAM 63.8 ГиБ) запуск GigaChat 4 37B-A4B (37B total / 4B active) в GGUF Q4_K_M: какой движок и какая конфигурация дают приемлемую скорость, где реальный контекст, и окупается ли MTP-3 по сравнению с обычным декодингом. Модель гибридная: 24 Gated DeltaNet + 8 DSA-слоёв, 192+1 эксперт, indexer выбирает 2048 токенов; кэш небольшой, но scoring индекера растёт с глубиной.

## Гипотеза и переменные

Узкое место — не веса (21.7 ГиБ помещаются в RAM), а CPU-индексер DSA-слоёв и отсутствие экспертов в VRAM. Поэтому на коротком контексте возможны ~20 tok/s, а на 32K decode падает из‑за O(pos) scoring. Движок с собственным forward (RustingStrata, commit `e2d6e67`) идёт первым; llama.cpp из PR #32767 используется как контроль с MTP-3 и tool calling. Меняем по одному фактору: движок → контекст → `STRATA_DS_CHUNK` → размещение экспертов → MTP.

| Вариант | Движок | Веса | Спекуляция | Контекст |
|---|---|---|---|---|
| RS | RustingStrata `e2d6e67`, CUDA | Q4_K_M | нет (MTP не запускается) | 8192–32768 |
| LL | llama.cpp PR #32767 | Q4_K_M | off | 8192–32768 |
| LL-MTP | llama.cpp PR #32767 | Q4_K_M | `draft-mtp`, n=3 | 8192–32768 |

## Прогноз (оценка по коду и аналогам, не измерение)

| Глубина | Decode, tok/s | Причина |
|---|---|---|
| ≤2K | 15–30 (центр ~20–25) | аналоги на 3060 12 GB: Gemma4-A4B 29, Inkling2 31–35, Kolibri 33 |
| 8K | 12–20 | индексер начинает оценивать весь префикс |
| 32K | 5–12 | `select()` на CPU: `pos × 64 голов × 128 dim` × 8 DSA-слоёв ≈2.1e9 MAC/токен |
| 64K+ | <5 без переноса индекера на GPU | тот же O(pos) член |

KV из исходников: MLA f16 ≈9 КиБ/токен + indexer f32 ≈4 КиБ/токен = **≈13 КиБ/токен** (~0.4 ГиБ на 32K). Память не главный ограничитель. Вендор на 8×H100: 16.8→25.0 tok/s с MTP-3 (acceptance 0.596); на batch 16 MTP медленнее (676.6→635.2) — на этой карте выигрыш надо мерить, не предполагать.

## Протокол

1. **Compatibility smoke.** Бинарник собран офлайн из vendor (`D:\tmp\RustingStrata`, `cargo build --release --offline`). `STRATA_NVRTC` → `nvrtc64_120_0.dll` из CUDA 12.8 (в `System32` DLL нет). Явный `--ctx 32768` — иначе движок возьмёт 1 048 576 из GGUF. Короткий запрос 17×24, greedy, thinking off.
2. **Скорость.** Промпты 143 / 512 / 2048 / 8192 / 16384 / 32768, 64 токена, 3 повтора, temperature 0, clock не меняем. Метрики: cold TTFT, prefill, decode, VRAM/RAM до и после. Замер через [gigachat4_bench.py](gigachat4_bench.py) (usage + server timings в JSONL).
3. **Ёмкость.** Две точки `--ctx 8192/32768` → МиБ/токен; затем реальная загрузка 32K, needle на 50 % глубины и reasoning-probe. Needle не доказывает качество рассуждений.
4. **Индексер.** `STRATA_DS_PROF=1` печатает attn/ffn ms, hit/miss экспертов и долю индекера — это позволяет подтвердить или опровергнуть прогноз из раздела «Прогноз».
5. **Размещение/чанк.** `STRATA_DS_CHUNK` 256/512/1024/2048/4096; адаптивный `STRATA_DS_CPU_SHARE` против `--fixed-experts`; `STRATA_DS_NOPREFETCH` для оценки page cache.
6. **Качество.** Teacher-forced top-1/KLD против llama.cpp через `STRATA_DS_DUMP` + `tools/parity.py`; отдельно русский, код, JSON. Tool calling проверяется только в llama.cpp (в RustingStrata его нет).
7. **Решение.** Раздельные таблицы для RustingStrata и llama.cpp/MTP; ни один прогноз не публикуется как измерение.

## Артефакты и evidence

- Модель: `D:\AI\models\hf\ai-sage\GigaChat4-37B-A4B-Q4_K_M\GigaChat4-37B-A4B-Q4_K_M.gguf` (SHA-256 записывается в manifest после загрузки).
- Движок: `D:\tmp\RustingStrata\target\release\rustingstrata.exe`, source commit `e2d6e67`, версия `1.4.2` (релиз 1.4.2 этот коммит не содержит).
- Raw evidence: `D:\AI\evidence\benchmark-models\GIGACHAT4\<run-id>\` (в Git не попадает).
- Отчёт: `docs/RESULTS/2026-11-28_GIGACHAT4-engine-context.md` (создаётся после замеров).

## Ограничения

- Лицензия Noncommercial License for individuals 1.0.
- RustingStrata: greedy, без tool calls, без stop strings, thinking внутри `content`; Vulkan не тестирован автором (здесь CUDA).
- Слот llama-swap с Qwen3.8-Flash-Next выгружен с явного разрешения пользователя; восстанавливается после завершения экспериментов.
- На `srv-test` нет DNS/интернета: исходники и модель доставлены с других хостов; cargo-зависимости собраны в локальный vendor.
