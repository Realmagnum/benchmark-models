# A10: DFlash2 против MTP на Qwen3.6-35B-A3B — воспроизведение

Дата замера: 2026-09-08  
Стенд: Windows 11, RTX 4060 Ti 16 GB, 64 GB RAM, CUDA 12.8  
Проект: `D:\!Projects\benchmark-models`

## Итог

На одном и том же target-файле Qwen3.6-35B-A3B и одинаковых условиях:

| Режим | Context | Средний TG | VRAM | Запросов |
|---|---:|---:|---:|---:|
| Baseline, без speculation | 64k | 85.90 t/s | 12710 MiB | 4 |
| MTP n3 | 64k | 73.40 t/s | 15784 MiB | 4 |
| **DFlash n4** | **64k** | **145.15 t/s** | **14678 MiB** | **4** |
| DFlash n8 | 64k | 126.25 t/s | 14923 MiB | 4 |
| DFlash n15 | 64k | 103.12 t/s | 15371 MiB | 4 |
| **DFlash n4** | **262k** | **122.03 t/s** | **15938 MiB** | **6** |

На 64k DFlash n4:

- в **1.98 раза быстрее MTP n3**: 145.15 / 73.40;
- в **1.69 раза быстрее baseline**: 145.15 / 85.90.

На 262k DFlash n4 пережил **6 последовательных запросов без падения**.

## Важное про DFlash GGUF

Рабочий файл:

```text
D:\LMStudio\models\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf
```

Размер: `421060896` bytes.

Файл из `abhinand/Qwen3.6-35B-A3B-DFlash-GGUF` использовать нельзя с этим loader: он завершается ошибкой:

```text
DFlash model requires 'target_layers' in GGUF metadata
```

## Runtime

Использовался свежий mainline llama.cpp:

```text
D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12-e1\bin\llama-server.exe
version: 0.3.0-dev (build 51, commit 458681e)
```

CUDA DLL должны быть в PATH:

```bat
set PATH=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;%PATH%
```

Перед замерами:

```bat
nvidia-smi --lock-gpu-clocks=2800
```

## Файлы моделей

Target:

```text
D:\LMStudio\models\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf
```

MTP draft:

```text
D:\LMStudio\models\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-MTP-UD-Q3_K_XL.gguf
```

DFlash draft:

```text
D:\LMStudio\models\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf
```

## Параметры сервера

### Общие

```text
-ngl 999
-c 65536              # для короткого A/B; для long-context: 262144
-np 1
-ctk q4_0 -ctv q4_0
-fa on
-t 12
-b 2048 -ub 512
--alias local
--host 127.0.0.1 --port 8110
```

`-np 1` обязателен для честного single-stream сравнения и длинного контекста.

### Baseline

Не передавать `--model-draft` и `--spec-type`.

### MTP n3

```text
--model-draft Qwen3.6-35B-A3B-MTP-UD-Q3_K_XL.gguf
--spec-type draft-mtp
--spec-draft-n-min 1
--spec-draft-n-max 3
--spec-draft-ngl all
```

### DFlash n4

```text
--model-draft Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf
--spec-type draft-dflash
--spec-draft-n-min 1
--spec-draft-n-max 4
--spec-draft-ngl all
```

У рабочего DFlash-файла loader сообщает:

```text
block_size=16
n_extract=8
```

`n-max=4` выбран экспериментально: на 64k n8 и n15 медленнее из-за падения acceptance.

## Быстрый ручной запуск DFlash

Из Git Bash:

```bash
cd /d/!Projects/benchmark-models
export PATH="/c/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.8/bin:$PATH"
nvidia-smi --lock-gpu-clocks=2800

M='D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF'
S='src-llama/llama.cpp/build-cu12-e1/bin/Release/llama-server.exe'

"$S" \
  -m "$M/Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf" \
  --model-draft "$M/Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf" \
  --spec-type draft-dflash \
  --spec-draft-n-min 1 \
  --spec-draft-n-max 4 \
  --spec-draft-ngl all \
  --alias local \
  -ngl 999 \
  -c 262144 \
  -np 1 \
  -ctk q4_0 -ctv q4_0 \
  -fa on \
  -t 12 -b 2048 -ub 512 \
  --host 127.0.0.1 --port 8110
```

Для 64k заменить `-c 262144` на `-c 65536`.

Проверка готовности:

```bash
curl -s http://127.0.0.1:8110/health
```

Ожидается:

```json
{"status":"ok"}
```

## Как выполнялся один запрос

Каждый запрос отправлялся в OpenAI-compatible completion endpoint:

```json
{
  "prompt": "Write a Python function to compute the nth Fibonacci number and explain it.\n",
  "n_predict": 200,
  "temperature": 0,
  "seed": 7,
  "cache_prompt": false
}
```

Endpoint:

```text
POST http://127.0.0.1:8110/completion
```

Из ответа бралось поле:

```text
response.timings.predicted_per_second
```

Именно это значение является TG в таблицах. `wall` не использовался как основной TG, потому что включает prompt processing и общую задержку запроса.

## Набор из четырёх промптов для 64k A/B

```text
Write a Python function to compute the nth Fibonacci number and explain it.
Explain in detail how TCP three-way handshake works.
Write a regex to validate IPv4 addresses in Python.
Describe the main data structures in Python and their use cases.
```

Для 262k stability probe использовались шесть последовательных запросов:

```text
Write a Python function to compute the nth Fibonacci number and explain it.
Explain in detail how TCP three-way handshake works.
Write a regex to validate IPv4 addresses in Python.
Describe the main data structures in Python and their use cases.
Write a function to reverse a linked list in place.
Explain what a semaphore is and give a code example.
```

## Как получить среднее

Для 64k:

```python
mean_tg = sum(predicted_per_second_values) / 4
```

DFlash n4 фактические значения:

```text
171.5270, 119.3238, 167.5574, 122.1724
mean = 145.15 t/s
```

Для 262k:

```text
153.5565, 106.1333, 147.1145, 108.5880, 105.6550, 111.1243
mean = 122.03 t/s
```

## Артефакты в репозитории

Основной отчёт:

```text
docs/RESULTS/2026-09-08_a10-dflash-vs-mtp.md
```

Этот пошаговый guide:

```text
docs/RESULTS/2026-09-08_a10-reproduction-guide.md
```

Скрипты:

```text
scripts/a10_dflash_sweep.py
scripts/a10_dflash_262k_probe.py
```

Результаты:

```text
scripts/a10_sweep_results.jsonl
```

Логи:

```text
scripts/a10_dflash_n4_64k.log
scripts/a10_dflash_n8_64k.log
scripts/a10_dflash_n15_64k.log
scripts/a10_dflash_n4_262k.log
scripts/a10_mtp_n3_64k.log
scripts/a10_baseline_64k.log
```

## Ограничения интерпретации

- Это single-stream raw completion benchmark, не throughput при нескольких параллельных пользователях.
- Acceptance зависит от prompt/workload; поэтому сравнивались одинаковые промпты.
- DFlash draft target-specific: этот draft предназначен для Qwen3.6-35B-A3B и не переносится на Gemma4.
- DFlash-результат lossless в смысле speculative verification: финальные токены подтверждает target-модель.
- 262k означает рабочий `-c 262144` на новом runtime; старый `34af94c` на этой задаче падал с `GGML_ASSERT`.
