# Betelgeuse v0.10.1 на RTX 4060 Ti 16 ГБ / Windows: сборка SM89 и сравнение с текущими Qwen4-профилями

Дата: 2026-12-16. Цель: собрать Betelgeuse-AI/Betelgeuse под нашу карту (RTX 4060 Ti, sm_89,
Windows, CUDA 12.8), проверить на уже скачанных моделях Qwen4 и сравнить с нашими профилями
Strata/alesha/llama.cpp из `llama-swap` по скорости, длинному контексту и качеству.

## Сборка

- Источник: `https://github.com/Betelgeuse-AI/Betelgeuse`, тег **`v0.10.1`**, commit
  `14e996ab6dde304e9228ff833fc5872c849b9687` (клонировано в `D:\AI\projects\betelgeuse`).
- Окружение: MSVC 19.44.35226.0 (VS 2022 Community), NVCC 12.8.93 / CUDA Toolkit 12.8,
  CMake 4.3.3 + Ninja, `GGML_CUDA=ON`, `GGML_CUDA_FA=ON`, `GGML_CUDA_GRAPHS=ON`,
  `GGML_CUDA_ARCHITECTURES=89`, `CMAKE_CUDA_ARCHITECTURES=89`, `GGML_NATIVE=OFF`,
  `GGML_AVX2/FMA/BMI2/F16C=ON`, `GGML_CUDA_CCCL_VERSION=v3.3.4` (CCCL скачан FetchContent:
  `CUB_VERSION == 300304` нужен для `GGML_CUDA_QSA_SELECTOR`),
  `LLAMA_BUILD_INKLING2_ENGINE=OFF` (Windows-пакет только GGUF; native Inkling не собирался).
- Собраны `bel-server.exe`, `bel-cli.exe`, `bel-monitor.exe` (`--version`:
  `0.10.1 (build 1, commit 14e996a)`). SHA-256: `bel-server.exe`
  `9fb89f93…05910a69`, `llama.dll` `138efd1b…c9bc7ef9`, `ggml-cuda.dll`
  `628bcc5d…2f9ac3cb`.
- Без локальных правок исходник v0.10.1 на Windows/SM89 не собирается/не запускает BasinKV;
  патч сохранён в `experiments/SWIFTQWEN4/betelgeuse-sm89.patch` (5 файлов, +11/−8 строк):
  1. `src/llama-moe-cache.cpp` — POSIX `open/O_RDONLY` (блок `BEL_EXPERT_FILE_PREAD`) обёрнут в
     `#ifndef _WIN32` (иначе MSVC C2039/C2065/C3861).
  2. `src/CMakeLists.txt` — `llama` target `CUDA_ARCHITECTURES` с жёсткого `86` на
     `${CMAKE_CUDA_ARCHITECTURES}` (иначе встроенные CUDA-ядра qsa/moe компилировались для sm86).
  3. `ggml/src/ggml-cuda/lightning-indexer.cu` — в `ggml_cuda_lightning_indexer_supported` разрешён
     `GGML_CUDA_CC_ADA_LOVELACE` (иначе host-store падает с `BEL_QSA_HOST_MIB requires a CUDA
     backend with tiled QSA support`; upstream разрешает только GA10X/SM86).
  4. `src/models/qwen4exp.cpp` — для host-store путь принудительно compact (`dense=false`,
     `width_max_compact=32`): иначе на первом prefill-батче `QSA selection exceeds the configured
     tile` (адаптивный выбор ширины использует текущие used cells, а не capacity).
  5. `tools/qsa-host/qsa-host-store.cu` — верхняя граница `plan()` поднята `32*2304 -> 64*2304`
     для того же tile-фикса.

## Модели и черновик

- **UD-IQ4_XS** (уже был скачан): `Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf` (19,11 GiB) +
  `...-00002-of-00002.gguf` (10,73 GiB, PLE) — рекомендованный Betelgeuse таргет; движок
  игнорирует неиспользуемые тензоры `blk.40.*` (патченная MTP-голова).
- **Swift IQ3_XXS** (уже был скачан): `Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf`
  (14,47 GB) + UD-IQ4_XS PLE shard 2 — Betelgeuse загрузил и обслужил (GSQ-RCO shard 2 PLE
  upstream отсутствует, используется UD PLE).
- **Sagittarius-A** (DFlash2 MXFP4 draft, скачан с HF `Betelgeuse-AI/sagittarius-a`):
  `Qwen4-35B-A3B-DFlash2-MXFP4.gguf`, 221 253 280 B, SHA-256 `98f618f2…4dff68` — совпал.
- Inkling 2 Mini native не тестировался: оригинальный safetensors checkpoint не скачан, а
  native-путь Betelgeuse на Windows отключён (`LLAMA_BUILD_INKLING2_ENGINE=OFF`, Linux-only).

## Скорость на агентских задачах (legacy 32K, DFlash2+Sagittarius-A, batched verifier)

Профиль `legacy-*`: `-c 32768 -b 512 -ub 512 -fa on -ctk q4_0 -ctv q4_0 -ngl 99 -np 1
--n-cpu-moe 25 --moe-cache-mib 4096 --moe-cache-cpu-share 0 --prefill-min-tokens 4096
--prefill-ubatch 4096`, `spec-type=draft-dflash2`, adaptive width 1..7, `--spec-verify batched`,
`--no-warmup`, `--fit off`. Payload'ы `steps-agent.json` (code-edit 4 739 ток., json-write ~6.3–6.5K,
diff-edit ~200).

| Модель / движок | code-edit TG / total | json-write TG / total | diff-edit TG / total | Prefill (code/json/diff) | Пик VRAM / RSS |
|---|---|---:|---:|---:|---:|
| **Betelgeuse legacy, Swift IQ3_XXS** | 103,1 / 49,4 с | 70,9 / 91,4 с | 70,3 / 6,05 с | 1481 / 1899 / 1922 tok/s | 13 044 MiB / 10,2 ГиБ |
| **Betelgeuse legacy, UD-IQ4_XS** | 77,4 / 71,8 с | 47,4 / 139,9 с | 50,9 / 6,59 с | 462* / 1733 / 1760 tok/s | 14 586 MiB / 12,8 ГиБ |
| Strata 0.1.79 Swift MTP4 (наш) | 249,2 / 20,9 с | 180,0 / 36,8 с | 147,8 / 3,1 с | ~2,8K на 247K | 14,1 ГиБ |
| **Strata alesha Swift DFlash2+shadow (наш лучший)** | **301,7 / 21,1 с** | **216,4 / 32,0 с** | **151,5 / 3,6 с** | ~2,4–2,8K | 13–14 ГиБ |
| llama.cpp IQ2 MTP4 (наш маршрут) | 38,1 декод (ub1024) / 43,3 (ub512) | — | — | 792 на 73K | — |

\* первый запрос после загрузки (холодный page cache экспертов); последующие prefill 1,7–1,9K.
Драфты Betelgeuse Swift: 3561/5513 (64,6%) code, 3862/10989 (35,1%) json, 162/302 diff;
UD: 3539/5072 (69,8%), 3168/8176 (38,7%), 121/219. Итог: Betelgeuse legacy в 3–4 раза медленнее
нашего лучшего Strata DFlash2+shadow на агентских задачах; на llama.cpp-маршруте IQ2 он быстрее
нашего текущего IQ2 (но тот на другом кванте/контексте), однако не конкурирует со Strata.

## Длинный контекст

| Профиль / модель | Prompt | Контекст | Prefill | TTFT | Decode | Total | Пик VRAM / RSS | Finish / ответ |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Betelgeuse legacy Swift, 32K | 4 819 | 32K | 1481 | 3,4 с | 103,1 | 49,4 с | 13,0 ГиБ / 10,2 ГиБ | stop, ответ есть |
| Betelgeuse legacy UD-IQ4_XS, 128K (`-c 131072`, cache 2048) | 109 813 | 128K | 1230 | 89,5 с | 32,7 | 120,8 с | 13 956 MiB / 15,4 ГиБ | length (1024), связный ответ |
| Betelgeuse legacy UD-IQ4_XS, 256K (`-c 262144`, cache 1024), reasoning off | 247 524 | 256K | **1564** | 158,5 с | **19,7** | 179,9 с | 14 894 MiB / 17,4 ГиБ | **stop**, 420 ток., ответ по 4 пунктам |
| Betelgeuse legacy UD-IQ4_XS, 256K, reasoning high | 247 523 | 256K | 1120 | 221,4 с | 20,7 | 270,7 с | 14 894 MiB / 17,4 ГиБ | length (1024), reasoning |
| Betelgeuse BasinKV 512K capacity, UD-IQ4_XS (локальный SM89-патч) | 52 785 | 512K alloc | 153 | 344,8 с | **4,0** | 471,0 с | 12 262 MiB / 16,9 ГиБ | length (512) |
| Betelgeuse BasinKV 512K, тот же | 474 647 (attempt) | 512K alloc | ~94 (средн. до 225K ток.) | — | — | **прервано** | — | 225 293/474 647 ток. за ~2400 с; прогноз ~84 мин prefill |
| **Strata 0.1.79 Swift MTP4 1M (наш)** | 474 647 | 1M | **2287** | 208,2 с | **103,3** | ~250 с (copy) | 14 147 MiB | 512K retrieval/copy OK |
| **Strata 1M Swift MTP4 (наш)** | 902 114 | 1M | **1728** | 523,1 с | **77,9** | — | 14 153 MiB | ответ с верными фактами |
| Strata Swift MTP4 (247K, наш) | 247 531 | 1M cap | 2794 | ~89 с | 101,6 | 97,1 с | 14,1 ГиБ | — |

- **Legacy-потолок на нашей карте:** 247 524 токена (`-c 262144`), 14,9 ГиБ VRAM и 17,4 ГиБ RSS;
  дальше 262K legacy не проверялся. 120K и 247K (reasoning off) дали связные ответы, но
  247K-ответ с reasoning high не уложился в 1024 токена (finish=length).
- **BasinKV 512K** на нашем SM89-билде запускается только с локальным патчем (upstream разрешает
  tiled QSA только GA10X/SM86). Даже после фикса ширины тайла populated-режим оказался
  непрактичным: 52 785 токенов — 153 tok/s prefill и 4,05 tok/s decode (471 с), 474K — ~94 tok/s
  среднего prefill и ~84 мин только на prefill; прогон прерван. Это согласуется с оговоркой
  Betelgeuse: 512K — capacity, populated 512K не квалифицирован; для GSQ-RCO на BasinKV LONG
  заявлена деградация выше 32K populated (не проверяли дальше).
- Для сравнения: наш Strata Swift 1M на 902K токенах даёт 1728 tok/s prefill / 77,9 tok/s decode
  при 14,15 ГиБ VRAM; на 512K — 2287/103,3. Betelgeuse legacy на 247K медленнее в ~4–5 раз по
  decode и ~2 раза по prefill; 512K populated на нашем билде практически не работает.

## Качество (6 exact-answer задач SWIFTQWEN4, greedy, без спекуляции)

| Модель / движок | low | xhigh | Wall low / xhigh | Ошибка |
|---|---:|---:|---:|---|
| Betelgeuse Swift IQ3_XXS (no-spec) | **5/6** | **5/6** | 14,9 / 21,3 с | r6-bytes: 12 (low) / 36 (xhigh) |
| Betelgeuse UD-IQ4_XS (no-spec) | **5/6** | **5/6** | 18,0 / 47,5 с | r6-bytes: 36 / 36 |
| Strata Swift IQ3_XXS (наш, для сравнения) | 5/6 | 5/6 | 7,4 / 12,1 с | r6-bytes: 3 (low) / 5 (xhigh) |
| Strata base IQ3_XXS (наш, для сравнения) | 4/6 | 5/6 | 16,6 / 145,1 с | r6-bytes / r4 |

Балл считается по strict-ключу `r6-bytes = 35`; в отчёте SWIFTQWEN4 отмечено, что при корректной
конверсии 35/36 — допустимая разница floor/ceil. На этом малом наборе качества Swift и UD-IQ4_XS
с Betelgeuse не хуже наших результатов (5/6); это smoke, а не полноценная оценка кванта.

## Вывод

- Betelgeuse v0.10.1 **собирается на Windows/MSVC/CUDA 12.8 для sm_89 только с локальными
  правками** (Windows-пакет upstream — GGUF-only, SM86; наша сборка — форк с патчем).
- Наши уже скачанные модели подходят: UD-IQ4_XS и Swift IQ3_XXS (+ UD PLE shard) грузятся;
  Sagittarius-A DFlash2 (MXFP4) работает, качество на 6 задачах 5/6 low/xhigh.
- Но для нашего стенда **Betelgeuse не даёт выигрыша**: legacy-скорость в 2–4 раза ниже Strata
  Swift MTP4/DFlash2+shadow; максимум legacy-контекста 247K при 20 tok/s decode и 17,4 ГиБ RSS;
  512K BasinKV на SM89 либо не поддерживается upstream, либо после патча даёт 4 tok/s decode /
  ~84 мин prefill на 474K. Новый профиль в llama-swap не добавляли — практической пользы для
  текущего 4060 Ti/Windows-стенда нет; сборка и патч сохранены для возможных будущих версий
  (Windows-пакет, исправленный SM89/QSA-путь, или как альтернатива llama.cpp IQ2).

## Evidence

- `D:/AI/evidence/benchmark-models/SWIFTQWEN4/20261216-betelgeuse-smoke-legacy-ud/`
- `20261216-betelgeuse-legacy-ud-dflash2-agent/`, `20261216-betelgeuse-legacy-swift-dflash2-agent/`
- `20261216-betelgeuse-legacy-ud-quality-{low,xhigh}/`, `20261216-betelgeuse-legacy-swift-quality-{low,xhigh}/`
- `20261216-betelgeuse-legacy-ud-120k/`, `20261216-betelgeuse-legacy-ud-247k/`,
  `20261216-betelgeuse-legacy-ud-247k-off/`
- `20261216-betelgeuse-smoke-basin512k/`, `20261216-betelgeuse-basin512k-ud-56k/`,
  `20261216-betelgeuse-basin512k-ud-480k/` (прерванный 474K прогон, лог прогресса)
- Скрипты/профили: `experiments/SWIFTQWEN4/betelgeuse_bench.py`,
  `experiments/SWIFTQWEN4/profiles/betelgeuse/`, `experiments/SWIFTQWEN4/betelgeuse-sm89.patch`,
  `experiments/SWIFTQWEN4/betelgeuse-steps-247k-off.json`.
