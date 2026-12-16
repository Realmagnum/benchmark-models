# V1004X — развёртывание и оптимизация лучшего Qwen4-профиля на 4× Tesla V100 + 512 ГБ RAM

Дата: 2026-12-16. Статус: **инструкция для агента-исполнителя на целевом хосте**, не отчёт об
измерении на V100. Все исходные числа ниже измерены на `srv-test`: Windows, RTX 4060 Ti 16 ГБ
(`sm_89`), 64 ГБ RAM, если не указано иное. Всё, что относится к V100 (`sm_70`), 4 картам и
512 ГБ RAM, помечено как **гипотеза/план проверки**, пока не подтверждено замером на целевом
хосте.

## 0. Цель и правила работы

Цель: развернуть лучший одиночный агентский профиль Qwen4 — **alesha-main Strata + Swift-Qwen4-35B-A3B
GSQ-RCO IQ3_XXS + DFlash2 pack + SuffixDrafter v5 / shadow JSON+diff drafter** — на 4× V100
(суммарно 64–128 ГБ VRAM, точную конфигурацию выяснить) с 512 ГБ RAM, проверить его на sm_70 и
подобрать параметры под эту машину.

Правила:

- Один тяжёлый GPU-эксперимент за раз. На `srv-test` перед тестами останавливать llama-swap
  `D:\!Projects\llama-swap\stop.ps1` и после тестов возвращать
  `Start-ScheduledTask -TaskName 'LlamaSwapLocal'`. На целевом хосте перед тестами убедиться, что
  нет других inference-процессов на V100 (`nvidia-smi --query-compute-apps=...`); llama-swap, если
  он там есть, останавливать так же и восстанавливать после.
- Не менять модель, квант, PLE и DFlash2 pack в ходе тюнинга. Идентичность артефактов фиксировать
  по SHA-256 в манифесте каждого прогона.
- Сохранять сырые логи/телеметрию в
  `D:\AI\evidence\benchmark-models\SWIFTQWEN4\20261216-v1004x-<шаг>/` (или на целевом хосте в
  зеркальный каталог и затем перенести/сослаться в отчёте); в Git — только компактный отчёт,
  манифест, профиль и runner, без весов и сырых логов.
- Все изменения стенда/профилей записывать в `CHANGELOG.md` с датой, причиной и ссылкой на
  evidence. Публичный GitHub-репозиторий `Realmagnum/benchmark-models` не должен содержать
  внутренних путей/токенов (правила маскирования — `AGENTS.md`).

## 1. Что именно разворачиваем

### 1.1 Артефакты (копировать байт-в-байт)

| Артефакт | Источник на `srv-test` | Размер / SHA-256 (префикс) |
|---|---|---|
| Swift pack `prepared079/pack/` (`dense.bin`, `tokenizer/`, `index.txt`, `conversions.json`, `compat-bf16.json`, `native_experts.txt`) | `F:/_AI/models/Qwen4-35B-A3B-GSQ-RCO/SWIFT/prepared079/pack` | `dense.bin` 1 868 714 496 B; `experts.bin` в pack нет — нативный IQ-путь читает GGUF |
| Swift trunk40 | `F:/_AI/models/Qwen4-35B-A3B-GSQ-RCO/SWIFT/prepared079/Swift-trunk40.gguf` | 15 051 128 064 B; SHA-256 `14366e76…` (совпал с SuperLogic trunk40) |
| Исходный Swift shard 1 (для provenance/перепаковки) | `F:/_AI/models/Qwen4-35B-A3B-GSQ-RCO/SWIFT/Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf` | 15 537 914 080 B; SHA-256 `f16bc2bd…` |
| PLE (обязательный shard 2) | `F:/_AI/models/Qwen4-35B-A3B-UD-IQ4_XS/UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf` | 11 520 258 240 B |
| DFlash2 pack | `F:/_AI/models/qwen4-dflash2/dflash2/dflash2-q4_0-sel4.pack` | 222 655 488 B; SHA-256 `5998c272…` |
| Expert profile (равномерный 40×256) | `F:/_AI/models/qwen4-dflash2/dflash2/expert-profile-40x256.bin` | 81 944 B |
| mmproj (vision, CPU) | `F:/_AI/models/Qwen4-35B-A3B-UD-IQ4_XS/mmproj-F16.gguf` | 899 283 200 B |
| MTP-рантайм Dec-7 (только для сравнительного маршрута MTP4) | `D:/AI/models/qwen4-mtp-dec7/rt-q4_0/` (`dense.bin` 67 713 024 B, `experts.bin` 452 984 832 B + txt) | ~521 МБ |
| Исходники движка alesha-main | `D:/AI/projects/alesha-main/Strata-main` (есть также `D:/AI/projects/alesha-main/src.tar.gz`) | дерево 0.2.30; `terminal/serve/server.py` SHA `99d378b371411348…`, `engine/src/program/generate.cpp` SHA `a17ca0cc25c4fc7e…` |
| Референсный Windows-бинарник (не копировать на V100!) | `D:/AI/projects/alesha-main/build-sm89/Release/strata.exe` | 77 390 848 B; SHA `bd1660c815d54276…` |

Ключевое отличие alesha-main от официального 0.1.79: **shadow-драфтер SuffixDrafter v5** (ленивые
JSON-escaped и unified-diff suffix automata в `engine/src/spec/suffix_drafter.cpp`) и сборка под
`q4_lite`; сам движок alesha-main без shadow даёт лишь ±3% к официальному 0.1.79.

### 1.2 Лучший профиль (эталон)

Эталон — `D:\!Projects\llama-swap\profiles\swift-qwen4-dflash2-shadow-1slot-1m.json`. Его
нельзя запускать на V100 как есть: `exe`, `cwd`, `lib_dirs`, `tokenizer`, пути в `args`,
`vision` и `CUDA_VISIBLE_DEVICES` привязаны к Windows/sm_89. Сохранить нужно **все флаги, env,
блоки `drafting`/`dflash2`/`vision`, `parallel: 1`**, изменив только пути/движок/топологию.

Ниже шаблон для Linux-цели; заменить `<ROOT>` на фактический каталог (например `/srv/qwen4`),
`<CUDA12_LIB>` — на каталог библиотек CUDA 12. Профиль положен в `<ROOT>/profiles/`.

```json
{
  "exe": "<ROOT>/engine/build-sm70/strata",
  "cwd": "<ROOT>/engine/terminal",
  "lib_dirs": ["<ROOT>/engine/build-sm70", "<CUDA12_LIB>"],
  "tokenizer": "<ROOT>/models/swift/prepared079/pack/tokenizer",
  "model_name": "swift-qwen4-dflash2-shadow",
  "host": "127.0.0.1",
  "open_browser": false,
  "parallel": 1,
  "drafting": "dflash2",
  "args": [
    "--pack", "<ROOT>/models/swift/prepared079/pack",
    "--native", "<ROOT>/models/swift/prepared079/Swift-trunk40.gguf",
    "--ple-gguf", "<ROOT>/models/ud-iq4-xs/Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf",
    "--ple-io", "direct",
    "--kv", "int8",
    "--kv-resident", "20480",
    "--max-context", "1048576",
    "--vram-reserve-mib", "900",
    "--expert-profile", "<ROOT>/models/dflash2/expert-profile-40x256.bin",
    "--expert-cache", "7000",
    "--expert-cache-per-layer",
    "--mmap-experts",
    "--prefill", "auto:8192",
    "--conversation-cache-mib", "16384",
    "--conversation-cache-min-free-mib", "0",
    "--suffix-draft", "4",
    "--lookup-chain", "0",
    "--lookup-max-t", "16",
    "--lookup-sizes", "4,8,12,16",
    "--spec", "6",
    "--draft-conf", "0.7",
    "--vision",
    "--conversation-cache-slots", "8",
    "--prompt-cache", "8"
  ],
  "env": {
    "CUDA_DEVICE_ORDER": "PCI_BUS_ID",
    "STRATA_RESIDENT_HEADROOM_GIB": "1",
    "QWEN4_SUFFIX_WAYS": "16",
    "QWEN4_SUFFIX_MIN_MATCH": "24",
    "QWEN4_SUFFIX_MAX_MATCH": "24",
    "QWEN4_DRAFT_BUCKETS": "0"
  },
  "dflash2": {
    "pack": "<ROOT>/models/dflash2/dflash2-q4_0-sel4.pack",
    "family": "qwen4",
    "tap": "block-input"
  },
  "vision": {
    "exe": "<ROOT>/engine/build-vision/strata-vision",
    "mmproj": "<ROOT>/models/ud-iq4-xs/mmproj-F16.gguf",
    "model": "<ROOT>/models/swift/prepared079/Swift-trunk40.gguf",
    "gpu": false,
    "threads": 6,
    "max_tokens": 300
  },
  "gpu": [0, 1, 2, 3],
  "layer_split": "auto"
}
```

Важные детали адаптации:

- **`CUDA_VISIBLE_DEVICES` убран из `env` намеренно.** Сервер (`child_env`) сам выставляет
  `CUDA_VISIBLE_DEVICES` по `gpu` (с порядком стадий), а потом применяет `cfg["env"]` поверх;
  оставленный `CUDA_VISIBLE_DEVICES: "0"` перекрыл бы `gpu: [0,1,2,3]` и запустил всё на одной
  карте.
- `gpu: [0,1,2,3]` — номера как в `nvidia-smi`; `layer_split: "auto"` заставляет сервер добавить
  `--layer-split auto`. Ручная равная нарезка для 40 слоёв: `"layer_split": "10,20,30"` (первый
  слой каждой следующей карты: 0–9, 10–19, 20–29, 30–39), а не количество слоёв.
- `--draft-conf 0.7` в профиле **фактически перекрывается сервером на 0.5** для DFlash2 (в логе
  старта движка видно `--draft-conf 0.5`). Не считать 0.7 эффективным параметром и не тюнить его
  вслепую.
- Переменные `QWEN4_SUFFIX_WAYS`, `QWEN4_SUFFIX_MIN_MATCH`, `QWEN4_SUFFIX_MAX_MATCH`,
  `QWEN4_DRAFT_BUCKETS` присутствуют в эталонном профиле, но в текущих исходниках и в
  `strata.exe` alesha-main **не читаются** (проверено поиском по дереву и строкам бинарника).
  Оставить их для байтовой воспроизводимости профиля, но не считать ручками тюнинга. Shadow
  включён по умолчанию; отключается `STRATA_SUFFIX_SHADOW=0` (для A/B-замера вклада shadow).
  Реальные параметры suffix-lookup — флаги `--suffix-draft 4 --lookup-chain 0 --lookup-max-t 16
  --lookup-sizes 4,8,12,16`.
- `--vision` можно временно убрать вместе с блоком `"vision"` на первом bring-up, если
  `strata-vision` для Linux ещё не собран; после сборки вернуть. `vision.gpu: false` — CPU-ридер,
  VRAM не занимает.

## 2. Почему этот профиль лучший: что дало максимум и что вредно

### 2.1 Максимальный эффект (измерено на 4060 Ti / одной карте)

| Находка | Эффект | Условия / цифры |
|---|---|---|
| **Shadow-драфтер SuffixDrafter v5** в alesha-main поверх DFlash2 | JSON write_file **216,4 tok/s** (+58% к официальному DFlash2 136,5; +20% к MTP4 180,0); code-edit 301,7; diff-edit 151,5 | один слот, агентские payload'ы; сам движок ±3%, ценность в shadow/suffix |
| **DFlash2 + suffix lookup, chain 0** | +55–59% decode на copy-heavy коде/JSON (DFlash2 174,1 → 276,7 на 4-тысячном edit; 512K: 122,6 → 194,9) | suffix 4, `--lookup-max-t 16`, `--lookup-sizes 4,8,12,16`, `--lookup-chain 0` |
| **`--kv int8 --kv-resident 20480`** (streaming из pinned RAM) | 512K: 2287 prefill / 103,3 decode (q4_0 в VRAM 90,8); 1M: 1728 / 77,9 (q4_0 59,2); пик VRAM 14,15 ГиБ | один слот, Swift IQ3_XXS, 10,31 ГиБ pinned RAM на 1M; позволяет 1M на 16 ГБ |
| **`--prefill auto:8192`** | 247K TTFT 194 → 78 с; prefill 975 → 2438 tok/s; 1M prefill 1728 tok/s | без роста пика VRAM; на split проверить отдельно |
| **DFlash2 q4_0-sel4 pack / block-input tap** | работает с Swift IQ3_XXS (trunk SHA совпал); сам pack ~0,6–0,7 ГиБ VRAM с буферами (MTP-слой не грузится); заменяет MTP-слой | `drafting: dflash2`, `dflash2: {pack, family: qwen4, tap: block-input}`, без MTP |
| **Conversation/return cache** | тёплый возврат TTFT 0,17–0,6 с против 17,1 с без prompt-cache; park/restore корректен | `--conversation-cache-mib 16384 --conversation-cache-slots 8 --prompt-cache 8`, `--conversation-cache-min-free-mib 0` |
| **Новая MTP-голова Qwen от 7 Dec** (для альтернативного маршрута MTP4, не для DFlash2) | Swift 247K: spec2 91,2 → spec3 96,1 → spec4 101,6; старая голова теряла 12–27% на spec4 | `--mtp <rt-q4_0> --mtp-q4 all --spec 4`; DFlash2 и MTP одновременно не грузятся |
| **`--batch-mtp` для официального MTP4 на 2 слотах** | ~114 → 130,5 tok/s суммарно (+14%) | только MTP4 + parallel 2; с DFlash2/alesha эффекта нет |

### 2.2 Вредно / не включать без доказанной причины

| Находка | Почему вредно / как проявляется |
|---|---|
| `--prefill-head-alias` (требует `--short-read 0`) | на 4060 Ti ломает prefill: 324–862 tok/s на коротких, 1237 против 2874 tok/s на 247K; TTFT 200,6 против 86,6 с. Держать выключенным. |
| `--lookup-chain 4` поверх DFlash2 | на copy-heavy: 276,7 → 232,3 tok/s (−16%): перестраивает окна и снижает принятие suffix-драфтов. Остаётся `0`. |
| `--kv fp16 --kv-resident 4096` | OVERFLOW: чтение 11,3 ГиБ из RAM, деградация; базовый рецепт — `int8` и resident не ниже 20480 (на V100 можно больше, см. §6). |
| `--kv q4_0` в VRAM на длинном контексте | на 4060 Ti медленнее int8 streaming: 512K 90,8 против 103,3; 1M 59,2 против 77,9. Не выбирать q4_0 ради экономии VRAM, пока не доказано обратное на V100. |
| `--batch-mtp` с DFlash2 | 123,7 против 123,4 tok/s — нулевой эффект; на layer split движок его вообще отбрасывает. |
| `--draft-conf 0.7` | сервер принудительно ставит 0.5; не путать с реальным значением. |
| `--lookup-max-t 16` + `STRATA_GDN_SPLIT=1` на 8-строчной сборке | на sm_70 движок сбрасывает `STRATA_GDN_SPLIT` или режет окно; сборка `STRATA_WINDOW_MAX_T=16` (см. §3) сохраняет и 16-окно, и GDN_SPLIT. |
| `STRATA_SM70_PERF=0` / `STRATA_DEFAULTS=026` | отключает 21 бит-эквивалентный sm_70-дефолт (см. §6.8); не трогать без причины. |

### 2.3 DFlash2 против MTP4

DFlash2 + shadow — лучший **одиночный агентский** профиль для JSON/code/diff. На прозе и длинном
prefill MTP4 сильнее: 56K проза 105,2 против 88,7; 247K retrieval 101,6 против 86,1; на 512K
copy-heavy DFlash2 выигрывает decode (194,9 против 180,9), но MTP4 выигрывает total (234,7 против
249,9 с) за счёт prefill (2278 против 2104). На V100 это нужно перепроверить: sm_70-путь DFlash2
использует fallback attention без tensor cores (`dflash2.cu`, `attn_part_kernel`) и общие
GEMM-варианты, поэтому рейтинг DFlash2/MTP4 на Volta не гарантирован. Обязательный A/B на
целевой машине: (a) наш профиль DFlash2+shadow, (b) тот же движок с `STRATA_SUFFIX_SHADOW=0`,
(c) MTP4-профиль `swift-qwen4-iq3-xxs-1m.json` с `rt-q4_0` и `--spec 4`, (d) при необходимости
официальный 0.1.79.

## 3. Сборка alesha-main под V100 (`sm_70`, CUDA 12.x)

Готовый `build-sm89/Release/strata.exe` (Windows, sm_89) на V100 **не запустится**. Нужна
пересборка из того же дерева `Strata-main`; CUDA 13 не поддерживает Volta, поэтому только
CUDA 12.x (проверено сообществом на 12.6/12.8; тулкит 12.8, драйвер с поддержкой CUDA 12+).

```sh
# 1. Движок (Linux, sm_70). В каталоге engine/ дерева Strata-main:
cmake -S engine -B build-sm70 -G Ninja -DCMAKE_BUILD_TYPE=Release \
      -DSTRATA_ENABLE_CUDA=ON -DSTRATA_NATIVE_EXPERTS=ON -DSTRATA_BUILD_TESTS=OFF \
      -DSTRATA_EXPERIMENTAL_SM60=ON -DCMAKE_CUDA_ARCHITECTURES=70 \
      -DSTRATA_GEOMETRY=q4_lite -DSTRATA_WINDOW_MAX_T=16
cmake --build build-sm70 --target strata -j "$(nproc)"
./build-sm70/strata --version

# 2. CPU-ридер картинок strata-vision (если нужен --vision):
cmake -S terminal/tools/vision -B build-vision -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build-vision --target strata-vision -j "$(nproc)"
```

Проверить в `build-sm70/CMakeCache.txt` (или в configure summary): `STRATA_ENABLE_CUDA=ON`,
`STRATA_NATIVE_EXPERTS=ON`, `STRATA_EXPERIMENTAL_SM60=ON`, `STRATA_GEOMETRY=q4_lite`,
`CMAKE_CUDA_ARCHITECTURES=70`, `STRATA_WINDOW_MAX_T=16`. Без `STRATA_EXPERIMENTAL_SM60=ON`
конфигурация sm_70 не собирается. `STRATA_WINDOW_MAX_T=16` явно фиксирует 16-строчное окно
(для CUDA `q4_lite` `auto` тоже даёт 16, но явное значение исключает сюрпризы с
`STRATA_GDN_SPLIT=1` и `--lookup-max-t 16`). `STRATA_BUILD_SPLIT` оставить `OFF`: all-cards
split-engine не для sm_70/DFlash2.

Если цель на Windows: те же параметры CMake с MSVC/Ninja и CUDA 12.x; пути и запуск через
PowerShell/`.exe`. На Linux Python-зависимости сервера: `python3 -m venv`, `pip install -r
terminal/requirements.txt` (проверить фактический файл в дереве). CUDA-библиотеки для `lib_dirs`
— системный `/usr/local/cuda-12.x/lib64` или pip-пакеты nvidia; путь должен быть в
`LD_LIBRARY_PATH`/`lib_dirs`.

Известные ограничения, требующие проверки на старте:

- DFlash2 на sm_70 официально не тестировался («untested» в `drafting.py`); в `dflash2.cu`
  tensor-core kernels (`STRATA_DF2_TC_SM80`) для `< sm_80` отключены и выбирается обычный
  `attn_part_kernel`. **Обязательно** проверить качество/отсутствие циклов и скорость DFlash2
  на V100 (см. §5), а не принимать переносимость на веру.
- `QWEN4_*` env из профиля инертны (см. §1.2); shadow-кодек и suffix drafter — CPU-часть,
  архитектурно-независимы.
- `strata-vision` для Linux можно взять из Linux-пакета движка 0.2.30 или собрать командой выше.

## 4. Развёртывание и первый запуск

1. **Инвентаризация цели** (в манифест): `uname -a`, `nvidia-smi -q` (модель V100, 16/32 ГБ,
   power limit, ECC, clocks, throttle), `nvidia-smi topo -m` (NVLink/PCIe, NUMA), `lscpu`, `free
   -h`, `df -h`, `nvcc --version`, версия драйвера, версия Python, версии/хеши исходников
   alesha-main и собранного `strata`, SHA-256 всех артефактов модели/DFlash2/PLE/профиля.
   Зафиксировать, 512 ГБ — это host RAM (не unified). Проверить, что карты не заняты.
2. **Копировать артефакты** на быстрый NVMe (модели/DFlash2/PLE/mmproj) в каталоги без пробелов;
   скопировать дерево `Strata-main` (или `src.tar.gz`) и собрать движок/vision по §3.
3. **Сделать профиль** по шаблону §1.2; проверить, что в `env` нет `CUDA_VISIBLE_DEVICES`, а
   `gpu`/`layer_split` на месте. Сохранить отдельно версии профиля для одно-карточного
   bring-up (`gpu: [0]`) и 4-карточного split (`gpu: [0,1,2,3]`).
4. **Запуск сервера** (порт свободный, например 18110):
   ```sh
   PYTHONPATH=<ROOT>/engine/terminal \
     python3 -u <ROOT>/engine/terminal/serve/server.py --engine strata \
       --config <ROOT>/profiles/alesha-dflash2-shadow-1slot-1m.json \
       --host 127.0.0.1 --port 18110 --no-api-key
   ```
   Для llama-swap-маршрута на цели использовать ту же команду в `cmd` (не копировать
   Windows-пути из `srv-test`). На `srv-test` ничего не менять без явной просьбы; если идёт
   локальный тест — сначала `stop.ps1`, после — `Start-ScheduledTask -TaskName 'LlamaSwapLocal'`.
5. **Первый bring-up — одна карта**, `gpu: [0]`, 1 слот, `max_context 1048576`: убедиться, что
   движок sm_70 стартует, модель/DFlash2/shadow грузятся, `/health` отдаёт `context 1048576`,
   smoke-ответ корректен. Только потом переключать `gpu: [0,1,2,3]` и `layer_split: "auto"`.
   Если на split старт ругается на `--mmap-experts` с нативным IQ-pack (ограничение из
   `MULTI_GPU.md`), заменить на `--resident-experts` (или убрать `--mmap-experts` — на 512 ГБ RAM
   обычная RAM-арена помещается) и записать это отдельным изменением/замером.
6. **Аудит стартового лога** (сохранить целиком в evidence):
   - версия движка и архитектура (sm_70, CUDA 12.x);
   - решение layer split: `layer split: layers ...` по картам; при `auto` — `layer split auto:
     K=...`, `FEWER CARDS`, `card order ...`;
   - KV: `--kv int8`, `--kv-resident`, число cells, pinned RAM;
   - expert cache: число слотов/карту, сколько пар из 10 240 резидентны (цель — все);
   - `... MiB of VRAM free with everything loaded`; отсутствие `LOW:`/предупреждений о нехватке
     VRAM/RAM; при `--mmap-experts` — какой источник экспертов выбран;
   - строка драфтера: `--draft dflash2`, `--draft-model ...`, `--draft-tap block-input`,
     `--draft-conf 0.5`, отсутствие MTP-слоя; drafting note, если DFlash2 применён не так;
   - vision: `READY`/ошибка, либо явное решение временно работать без vision.
   - `nvidia-smi` пик VRAM по каждой карте, RSS/pinned RAM процесса, power/clock/temp.

## 5. Ворота валидации до тюнинга

Все проверки — на целевом V100; фиксировать payload, точные числа токенов, ответы, логи движка,
`nvidia-smi` сэмплы. Без прохождения ворот параметры не тюнить.

1. **Smoke/ёмкость**: `/health` 1048576; `payloads/smoke.json` (ожидаемый ответ `3555`,
   `finish_reason=stop`); 512K payload (`payloads/code-edit-512k.json` / retrieval-480k) и 1M
   retrieval (`payloads/retrieval-900k.json`) — факты/needle находятся, ответ не обрезан
   (для DFlash2/shadow 1M NIAH на 4060 Ti не прогонялся — на V100 это обязательный тест, если
   1M заявляется рабочим).
2. **Качество**: `steps-quality-low.json` и `steps-quality-xhigh.json` (6 exact-answer задач):
   ожидание ≥5/6 (как у Swift на 4060 Ti; `r6-bytes` — известная неоднозначность floor/ceil
   35/36). JSON/code/diff payload'ы дают валидные ответы; проверить отсутствие зацикливаний и
   gibberish в DFlash2 на sm_70. Полезно сравнить greedy-выход DFlash2 с MTP4/no-spec на тех же
   промптах (спепуляция не должна менять качество; допустимы редкие разные формулировки).
3. **Vision/tools** (если vision включён): картинка через CPU-ридер — корректное описание;
   tool-call `calculator` возвращает tool_calls.
4. **Кэш**: тёплый follow-up после park/restore — TTFT резко падает (ориентир 4060 Ti: 0,17–0,6 с
   против 17,1 с без prompt-cache), ответы принадлежат своим сессиям (нет перепутывания).
5. **Скорость baseline на V100**: те же `payloads/code-edit.json`, `json-write.json`,
   `diff-edit.json`, `retrieval-247k.json`, `code-edit-512k.json`, 1M retrieval; минимум 2–3
   повтора (лучше interleaved с MTP4/без shadow). Считать decode/prefill/TTFT/total по логам
   движка (не только по клиентскому `prompt_per_second`), плюс принятые драфты. Сравнить с
   ориентирами 4060 Ti (216,4 / 301,7 / 151,5 JSON/code/diff; 512K prefill 2287, decode 103,3;
   1M prefill 1728, decode 77,9; пик 14,15 ГиБ) и зафиксировать фактический профиль V100.

## 6. Направления тюнинга на 4× V100 + 512 ГБ RAM (гипотезы, порядок A/B)

Менять **один фактор за раз**, сохранять профиль-победитель, каждый шаг — с evidence. Всё
ниже — предположения до замера на цели; проверять по startup-логу и фактическим цифрам.

### 6.1 Топология: 1/2/3/4 карты и split

- Базовая линия: 4 карты, `layer_split: "auto"`. Сравнить с 1 картой, 2 и 3 картами, а также с
  ручной равной нарезкой `layer_split: "10,20,30"` (и при необходимости `gpu_order`).
- Layer split — pipeline parallelism: токен проходит стадии последовательно, поэтому **decode
  на запрос может не ускоряться от 4 карт** (и даже чуть замедляться из-за hand-off), зато
  суммарный VRAM больше и **prefill длинных промптов** конвейеризуется между картами. Выбирать
  по реальному агентскому профилю (много длинного prefill → 4 карты; один короткий диалог на
  пределе скорости → сравнить с 1–2 картами).
- Проверить `nvidia-smi topo -m`: NUMA/PCIe. В сообществе 3×V100 две NUMA-локальные карты
  обгоняли 3 карты с cross-socket стадией; при 2 сокетах сравнить подмножества карт и
  локальность PLE/арены. `FEWER CARDS`/`LOW` в логе — повод перепроверить.
- `--split-skip-if-fits` (если карты 32 ГБ и всё влезает на одну) не включать по умолчанию:
  одна карта уберёт hand-off, но потеряет pipelined prefill; только после A/B.
- `--pipeline-windows 2` (NVIDIA, opt-in, для split): в доках +16–21% decode на некоторых
  конфигурациях; цена — ~160 МиБ кэша на карту и доп. состояние; на split с DFlash2 движок может
  отказаться (проверить лог). Тестировать в последнюю очередь, только после стабильного
  baseline и с проверкой качества/выходов.

### 6.2 Expert cache, mmap и RAM-арена

- На 4060 Ti 16 ГБ `--expert-cache 7000 --expert-cache-per-layer --mmap-experts` давало 8439
  из 10 240 пар в VRAM. На 4×V100 суммарно 64–128 ГБ VRAM: все 10 240 пар, скорее всего,
  помещаются целиком (в доках 3×V100-16GB с `--expert-cache auto` держали все 10 240 пар при
  int8 KV). Цель — **100% expert residency, 0 обращений к файлу**.
- Тестировать: `--expert-cache auto`; увеличенные значения (`10000`, `12000`, …) с контролем
  `free MiB with everything loaded`; убрать `--mmap-experts` / использовать `--resident-experts`
  (512 ГБ RAM позволяют держать полную RAM-арену, ~25–35+ ГБ pinned; это может ускорить
  холодный prefill/заполнение кэша и убрать файловый tier). Следить, чтобы RAM-арена не
  конфликтовала с conversation cache; `STRATA_RESIDENT_HEADROOM_GIB=1` можно оставить или
  увеличить после замера.
- Проверять по логу: число слотов на карту, resident pairs, `expert cache` строки; отсутствие
  `LOW`/paging; пик VRAM каждой карты. `--expert-cache` — бюджет в единицах самого большого
  blob; слишком большой на 16 ГБ карте приведёт к paging/деградации.

### 6.3 KV: `int8` и `--kv-resident`

- Базово `--kv int8 --kv-resident 20480`: на 4060 Ti это дало 0,2 ГиБ VRAM под KV и 10,31 ГиБ
  pinned RAM на 1M. На 4×V100 суммарный VRAM большой: **гипотеза** — поднять `--kv-resident`
  (32 768 → 65 536 → 131 072 → 262 144 → 524 288 → 1 048 576) и проверить, помещается ли KV
  полностью в VRAM (на 4 картах это может быть ~2,6 ГиБ/карту при 1M, если каждая карта держит
  KV только своих слоёв; смотреть фактический лог/VRAM). Ожидание: меньше streaming из RAM,
  быстрее длинный decode/prefill — до момента, когда KV начнёт вытеснять expert cache.
- `--kv q4_0` / `k8v4` — только как отдельный эксперимент при нехватке VRAM; на 4060 Ti q4_0
  был медленнее на длинном контексте.
- Проверять на 512K и 1M: prefill, decode, TTFT, pinned RAM, пик VRAM; без `LOW`.

### 6.4 Prefill chunk и буферы

- Базово `--prefill auto:8192`. На 4-карточном split с большим VRAM тестировать `auto:16384`,
  `auto:32768` (потолок NVIDIA split), а также для сравнения `auto:4096`/`2048`; ожидание —
  лучшее перекрытие конвейера и prefill на длинных промптах. Помнить: prompt path держит буферы
  на каждой карте (~1,5 ГиБ на карту при дефолтном chunk 2048; больше chunk — больше буферов),
  поэтому следить за `free VRAM`. На 4060 Ti `auto:8192` не увеличил пик VRAM и дал 247K TTFT
  194 → 78 с; на V100 проверить заново.
- `--prefill-pipe R` — opt-in для split, калибруется под конкретный ПК; низкий приоритет,
  тестировать после базовых побед.

### 6.5 RAM-режимы на 512 ГБ

- `--ple-io direct` (baseline) читает 10,7 ГиБ таблицу PLE unbuffered с SSD. На 512 ГБ RAM
  проверить `--ple-io ram` (таблица целиком в RAM): может помочь, если SSD/CPU медленные или
  есть конкуренция за I/O; на некоторых картах выигрыша не было. Сравнивать prefill/TTFT и
  загрузку RAM, оставить только при измеренном выигрыше.
- `--resident-experts` / отказ от `--mmap-experts` (см. §6.2); на dual-socket Linux проверить
  `STRATA_NUMA_ARENA=1` и локальность PLE/экспертов к NUMA-узлу активных карт (сообщество:
  NUMA-локальные карты быстрее cross-socket). Не включать `STRATA_ARENA_MMAP` без нужды.
- 512 ГБ RAM также снимают риск нехватки pinned RAM для 2 слотов (на 64 ГБ 2-слотовый 1M-профиль
  предупреждал о RAM), но `parallel` для лучшего одиночного профиля оставить 1.

### 6.6 Conversation cache, prompt cache и параллельные слоты

- Базово `--conversation-cache-mib 16384 --conversation-cache-slots 8 --prompt-cache 8
  --conversation-cache-min-free-mib 0`. На 512 ГБ RAM тестировать 65536/131072 МиБ, slots 16/32,
  prompt-cache 16/32. Ориентир: парк беседы ~53K токенов занимает ~1,0 ГБ RAM; 64 ГБ бюджета
  держат много сессий. Проверять тёплый возврат (TTFT), отсутствие evictions/утечек, корректность
  park/restore на двух сессиях.
- `parallel: 1` — для лучшего одиночного агента. Если нужна одновременная работа нескольких
  агентов, отдельно тестировать `parallel: 2`/`4`; учитывать, что DFlash2 на layer split рисует
  драфты только в последовательных окнах (`--batch-mtp` на split отбрасывается и для DFlash2
  бесполезен). Для многопользовательского сценария сравнить с MTP4-маршрутом + `--batch-mtp`
  (на 4060 Ti ~130,5 tok/s суммарно на 2 слотах) и выбрать по нагрузке.

### 6.7 DFlash2/spec/suffix-параметры

- Базово: `--spec 6 --draft-conf 0.7` (реально 0.5), `--suffix-draft 4 --lookup-chain 0
  --lookup-max-t 16 --lookup-sizes 4,8,12,16`.
- На layer split документация движка говорит, что lookup-окна (`--lookup-max-t`) остаются на 8
  (не 16), и `--batch-mtp`/per-slot drafts не работают как на одной карте. Это потенциально
  снижает вклад suffix-lookup на copy-heavy по сравнению с одной картой: **проверить** по логу
  движка/принятым драфтам и сравнить 1 карту против 4-карточного split на `diff-edit`/JSON.
  Если 16-окно критично, рассмотреть 1 карту (или 2) для агентского профиля, а 4 карты — для
  длинного prefill/большого контекста.
- Проверить `--spec 4/5/6/8` (для DFlash2 на 4060 Ti сервер использует 6; окно 8 движок может
  отклонить/замедлить), но `--draft-conf` без явного `user_args` всё равно станет 0.5.
  `STRATA_SUFFIX_SHADOW=0` — быстрый A/B вклада shadow; `--suffix-draft 0`/lookup off — вклада
  suffix. `--lookup-chain 4` не включать (вреден).
- Проверить, что DFlash2-путь на sm_70 не ломает выдачу: сравнение с no-spec/MTP4 на JSON,
  code-edit, diff-edit; при деградации качества — не использовать DFlash2 на V100 до выяснения
  (fallback на MTP4-профиль с Dec-7 головой).

### 6.8 V100-специфичные переключатели движка

На однородном `sm_70` движок сам включает 21 бит-эквивалентный дефолт (`STRATA_SM70_PERF`,
`STRATA_SM70_TABLE`, `STRATA_GDN_SPLIT`, `STRATA_ADAPT_OVERLAP`, `STRATA_TSUM`, ... — см.
`docs/NVIDIA_V100.md`). Не отключать их. После стабильного baseline — по одному, с A/B:

- `STRATA_Q8_INPLACE=1` — бит-эквивалентный prefill-деквант dense `Q8_0` (меняет порядок
  FP-накопления ~1e-7; на 2×V100 в паре с другими давало +7% decode и +151 слот GPU0).
- `STRATA_PF_WMMA=1` — FP16 tensor-core prompt experts (на 2×V100 64K: prefill +13,4%;
  ответы могут немного отличаться — обязательный quality smoke).
- `STRATA_FUSE_DECODE=1` — бит-эквивалентные fusion decode GEMV/MoE.
- `STRATA_GR_V70=1` — бит-эквивалентный token-split hyper-connection read (самопроверка на старте).
- `STRATA_PEER_HEAD_SPLIT=1` — только для пары карт с NVLink/peer (не для 4-карточного split);
  пропустить.
- `STRATA_NUMA_ARENA=1` — только dual-socket Linux с resident expert arena; проверять отдельно.
- Не включать `--prefill-head-alias` (вредно, см. §2.2), `--short-read 0` без причины,
  `--batch-mtp` с DFlash2, `--lookup-chain 4`.

## 7. Порядок работ агента (чек-лист)

1. Инвентаризация цели + манифест (GPU/VRAM/PCIe/NUMA/CPU/RAM/диск/драйвер/CUDA/версии/SHA
   артефактов).
2. Остановить конкурирующие GPU-процессы/llama-swap (на `srv-test` — `stop.ps1`; восстановление
   `Start-ScheduledTask -TaskName 'LlamaSwapLocal'` после).
3. Скопировать артефакты и исходники; проверить SHA-256; собрать `strata` sm_70 CUDA 12.x и
   `strata-vision`; записать хеши бинарников и флаги сборки.
4. Адаптировать профиль по §1.2 (убрать `CUDA_VISIBLE_DEVICES` из env, `gpu`, `layer_split`).
5. Bring-up на 1 карте: `/health`, smoke, лог движка, DFlash2/shadow draft, затем 4 карты +
   `layer_split auto`: аудит лога старта, smoke, 512K/1M retrieval, качество, кэш, vision.
6. Снять baseline-скорость на цели по payload'ам §5 (2–3 повтора/интерлив), включая A/B:
   DFlash2+shadow, DFlash2 с `STRATA_SUFFIX_SHADOW=0`, MTP4 spec4 с `rt-q4_0` (и/или
   официальный 0.1.79). Зафиксировать профиль-победитель.
7. Тюнинг по одному фактору в порядке: топология/нарезка (§6.1) → expert cache/mmap/RAM-арена
   (§6.2) → `--kv-resident` (§6.3) → prefill chunk (§6.4) → PLE/RAM/NUMA (§6.5) → conversation
   cache/parallel (§6.6) → DFlash2/spec/suffix (§6.7) → sm_70 env-переключатели (§6.8). После
   каждого шага — smoke + quality/retrieval-гейт, откат при регрессии/нестабильности.
8. Сырые логи/сэмплы — в
   `D:\AI\evidence\benchmark-models\SWIFTQWEN4\20261216-v1004x-<шаг>/`; итоговый отчёт с датой,
   конфигурацией, числами, ограничениями и ссылкой на evidence; обновить `CHANGELOG.md` (дата,
   причина, evidence) и, если менялись профили/маршруты, соответствующие файлы. Публикация —
   в Gitea `origin` и в публичный GitHub `Realmagnum/benchmark-models` после маскирования;
   внутренние хосты/токены/пути пользователя не публиковать.
9. Восстановить llama-swap/сервисы на `srv-test` (и на цели, если он там использовался).

## 8. Критерии готовности

- Профиль-победитель на 4× V100 (или обоснованно выбранное подмножество карт) стартует с
  `max_context 1048576`, `/health` и smoke OK; в стартовом логе нет `LOW`/overflow/paging;
  DFlash2 и shadow подтверждены (в т.ч. A/B с `STRATA_SUFFIX_SHADOW=0`).
- Пройдены quality 6 задач (≥5/6 low/xhigh), JSON/code/diff, 512K/1M retrieval (для 1M —
  обязательный needle, а не только smoke), park/restore кэша, vision/tool (если включены).
- Для V100 зафиксированы фактические prefill/decode/TTFT/пики VRAM/RAM/clock/power и сравнение
  с 4060 Ti-ориентирами и MTP4-маршрутом; понятно, какие гипотезы §6 подтвердились, какие нет.
- Сырые evidence сохранены, `CHANGELOG.md` обновлён, профили/отчёт опубликованы в Gitea и
  публичный GitHub без внутренних данных; `llama-swap` на `srv-test` восстановлен.

## Ориентиры 4060 Ti (для сравнения, не цель)

| Метрика | Значение |
|---|---|
| JSON write_file, 1 слот, shadow | 216,4 tok/s (официальный DFlash2 136,5; MTP4 180,0) |
| code-edit / diff-edit, shadow | 301,7 / 151,5 tok/s |
| 512K int8 streaming 20480 (MTP4-профиль, тот же KV-рецепт) | prefill 2287 tok/s, decode 103,3 tok/s, peak VRAM 14,15 ГиБ |
| 1M int8 streaming 20480 (902 114 ток., MTP4-профиль) | prefill 1728 tok/s, decode 77,9 tok/s, pinned RAM 10,31 ГиБ |
| 512K copy-heavy (int8 streaming) | DFlash2 194,9 decode / 249,9 с total; MTP4 180,9 / 234,7 с |
| 247K MTP4 (Dec-7 head) | spec2 91,2 → spec3 96,1 → spec4 101,6 tok/s |
| Тёплый возврат из кэша | TTFT 0,17–0,6 с против 17,1 с без prompt-cache |
| 2 слота | DFlash2+shadow ~123,7 tok/s суммарно; MTP4 + `--batch-mtp` ~130,5 |

Связанные материалы: `docs/RESULTS/2026-12-14_SWIFTQWEN4-swift-first.md`,
`experiments/SWIFTQWEN4/` (payloads, `serve_bench.py`, профили),
`D:\!Projects\llama-swap\profiles\swift-qwen4-dflash2-shadow-1slot-1m.json`,
`D:\AI\projects\alesha-main\Strata-main\docs\MULTI_GPU.md`, `docs\NVIDIA_V100.md`,
`docs\QWEN4_35B.md`.
