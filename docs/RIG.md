# Стенд (RIG) — srv-test

> Описание содержит исторические значения ОС, свободного места и старый commit mainline; перед запуском сверять среду и выбранный бинарник. Для Mirai использовать отдельный профиль из README и отчёта C24.

## Железо
| Компонент | Значение |
|---|---|
| Машина | srv-test (Windows 10, hostname srv-test) |
| GPU | NVIDIA GeForce RTX 4060 Ti **16 GB** (16380 MiB), Ada sm_89, 288 GB/s, L2 32 MB |
| RAM | 64 GB (обычно ~37+ GB свободно) |
| Диски | C: ~50 GB свободно, D: ~280 GB свободно |

## Софт
| Компонент | Версия/путь |
|---|---|
| CUDA Toolkit | **12.8** (`C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8`) — ОСНОВНАЯ для сборок |
| CUDA Toolkit | 13.2 (v13.2) — НЕ использовать для llama.cpp (медленнее, см. FINDINGS) |
| VS 2022 + CMake | для сборки llama.cpp-форков |
| Python | `python` = 3.11; `python3` = MS Store заглушка (не использовать) |
| LM Studio | :1234 (дефолтная модель Qwen3.6-35B-A3B-Q4_K_M, ~20 ГБ → частичная выгрузка) |

## Форки llama.cpp и их кванты
| Квант | Форк | Комментарий |
|---|---|---|
| Обычные Q4_K_M, IQ4_XS, Q8_0... | любой llama.cpp | — |
| IQ4_KS / IQ4_KT / KS-KT-семейство | **ikawrakow/ik_llama.cpp** | NV-only кернелы |
| **TQ3_4S / tq3_0 KV** | **turbo-tan/llama.cpp-tq3** | единственный с TQ3_4S (TheTom/llama-cpp-turboquant его НЕ имеет — проверено по ggml.h) |
| TQ3_1S / TQ4_1S / TURBO2-4_0 | TheTom/llama-cpp-turboquant | есть готовые Windows CUDA 12.4 бинарники (836 МБ) |

Проверка поддержки типа: grep `GGML_TYPE_*` в `ggml/include/ggml.h` форка.

## Грабли (проверено на практике)
1. **DLL CUDA 12.8**: бинарь, собранный с 12.8, при запуске падает с exit 127, если в PATH нет `v12.8\bin` → всегда `export PATH=".../v12.8/bin:$PATH"`.
2. **`python3` = stub** → использовать `python`.
3. **Кириллица в curl -d** из git-bash → «ill-formed UTF-8» (HTTP 500) → писать JSON через Python (`json.dumps().encode('utf-8')`).
4. **Парсер GGUF**: `metadata_kv_count` — u64; enum типов у форков свой (TQ3_4S id ≠ стандартному); для больших словарей (248k) заголовок > 8 МБ — читать 100+ МБ.
5. **Ложные watch-срабатывания**: `failed to fit params... already set by user` — предупреждение форка, не ошибка.
6. **--fit конфликтует с -ngl** — использовать одно из двух.
7. **mmproj**: без `--mmproj` image-запросы → 500; с `--no-mmproj-offload` веса проектора лежат в RAM (не в VRAM).
8. **Слот KV один** (`-np 1`): между запросами KV сохраняется, LCP-reuse работает; для чистых замеров — перезапуск сервера.
9. **Загрузка ≠ работа**: сервер может стартовать с 15.9 ГБ, но префилл большого промпта добавит compute-буферы → пик выше → держать запас ≥ 0.5 ГБ.
10. **LLM-модель на srv-test часто занимает VRAM** (LM Studio ~11.8 ГБ с загруженной моделью) — перед тестами выгружать.

## Полезные пути
- Модели: `D:\LMStudio\models\<author>\...`
- Проект: `D:\!Projects\benchmark-models\`
- Рантайм TQ3: `runtime-tq3\build-cu12\bin\Release\llama-server.exe`
- **Рантайм mainline (MTP merged): `runtime-mainline\build-cu12\bin\Release\llama-server.exe` (commit 34af94c, CUDA 12.8, sm_89)**
- Скачивание моделей: `archive_legacy/hf_download.sh` (историческая процедура) (авторизованный hf CLI; токен берётся из `.env` Hermes, в команды не печатать)
- Ссылки: CUDA 12.8.1 инсталлятор — `https://developer.download.nvidia.com/compute/cuda/12.8.1/local_installers/cuda_12.8.1_572.61_windows.exe`
