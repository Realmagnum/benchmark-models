# DFlash2 на Qwen3.6-35B-A3B: рабочие заметки

Этот документ содержит подготовку и итог C18. Полный отчёт: `RESULTS/2026-09-30_c18-dflash2-vs-dflash.md`.

## Что именно сравниваем

DFlash и DFlash2 — target-specific block-parallel draft-модели для lossless speculative decoding: окончательные токены всё равно принимает target. DFlash2 добавляет к DFlash локальные dynamic convolutions и selector кандидатов. Поэтому его нельзя включить флагом поверх старого DFlash GGUF: нужен отдельный DFlash2 draft с conv/selector tensors и metadata.

Контрольный режим — уже проверенный Qwen3.6-35B-A3B UD-Q3_K_XL + `Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf`, `draft-dflash`, `n-max=4`. Его зафиксированный результат: 74.28 t/s на коротких technical/coding prompts и NIAH PASS до 245k. См. `RESULTS/2026-09-18_q3-mtp-vs-dflash.md`.

## Зафиксированные источники

| Роль | Источник | Revision / файл | Локальное место |
|---|---|---|---|
| DFlash2 draft | `incoai/Qwen3.6-35B-A3B-DFlash2` | `51ef7b6923ad6c14cb1bb41c37a9041446496ab6`, `model.safetensors` | `D:\LMStudio\models\incoai\Qwen3.6-35B-A3B-DFlash2` |
| Target-HF metadata | `Qwen/Qwen3.6-35B-A3B` | фиксировать hash download в журнале C18 | `D:\LMStudio\models\Qwen\Qwen3.6-35B-A3B-config` |
| Q3 target GGUF | локальный unsloth | `Qwen3.6-35B-A3B-MTP-UD-Q3_K_XL.gguf` | `D:\LMStudio\models\unsloth\Qwen3.6-35B-A3B-MTP-GGUF` |

Draft весит около 1.05 GB. Для конвертации нужен target-HF каталог с `config.json` и tokenizer-файлами, но **не нужны** target-веса в safetensors: target уже представлен локальным GGUF.

## Подготовленные локальные артефакты (2026-09-29)

- Исходный `model.safetensors` скачан полностью и имеет SHA-256 `d1f16c0ff85afbe6166fabfae998af3ec16fa11da87da4391b5e0e0a7c796a4d`.
- Конвертация в `Qwen3.6-35B-A3B-DFlash2-Q8_0.gguf` завершилась успешно: 96 tensors, 559.5 MB; SHA-256 `ad3dcf05110fc722f9b4904bc280772078192de14f4f98d479c4b28d8ddadd26`.
- Конвертер распознал `DFlash2DraftModel`, импортировал target tokenizer и записал conv/selector tensors. Это доказывает совместимость на уровне формата; загрузка и inference всё ещё требуют smoke test свежим CUDA 12.8 runtime.
- Smoke test пройден локально свежим `llama-server` (commit `458681e`, CUDA 12.8, `sm_89`): Q3 target и DFlash2 Q8_0 загрузились с `draft-dflash`, block size 8, `n-max=4`. Один запрос на 8 generated tokens завершился без fallback; log показал draft acceptance `1.00000` (5/5). Этот короткий запуск подтверждает загрузку и верификацию draft, но не является производственным замером скорости.

## Итог C18 (2026-09-30)

- На 64k лучший DFlash2 — `n=3`: 70.51 t/s против 65.36 t/s у DFlash n4 (+7.9%), с меньшим VRAM.
- При выделенном контексте 131k DFlash2 n3 нестабилен: 41.16 t/s против 63.90 t/s у DFlash n4 (-35.6%); отдельные ответы упали до 22.16 и 16.27 t/s.
- Вывод: не заменять DFlash n4 в длинноконтекстном режиме. DFlash2 n3 можно повторно рассмотреть лишь как short-context эксперимент после исправления/объяснения деградации. Это не quality-fail: draft по-прежнему верифицируется target, но для кандидата, не прошедшего long-context gate, нерационально запускать NIAH и полную quality-батарею.

## Подготовка runtime и GGUF

1. Использовать исходник `src-llama\llama.cpp` с DFlash2 loader/graph. Зафиксировать commit до сборки. Бинарник `34af94c` старее поддержки DFlash2 и для C18 непригоден.
2. Собрать CUDA 12.8 runtime в новый каталог, не перезаписывая проверенную сборку. Проверить `llama-server --version` и наличие `draft-dflash` в `--help`.
3. Конвертер llama.cpp использует Python-пакеты из `requirements/requirements-convert-hf-to-gguf.txt`, в том числе PyTorch. Ставить их в изолированное окружение; не менять Python Hermes.
4. Конвертировать draft отдельным файлом. Базовая форма команды:

   ```powershell
   py -3 convert_hf_to_gguf.py `
     D:\LMStudio\models\incoai\Qwen3.6-35B-A3B-DFlash2 `
     --target-model-dir D:\LMStudio\models\Qwen\Qwen3.6-35B-A3B-config `
     --outtype q8_0 `
     --outfile D:\LMStudio\models\incoai\Qwen3.6-35B-A3B-DFlash2\Qwen3.6-35B-A3B-DFlash2-Q8_0.gguf
   ```

   Перед запуском сверить help конвертера: его интерфейс может измениться. Не считать конвертацию успешной до smoke-load в `llama-server`.

5. Успешный loader обязан распознать DFlash2 conv/selector metadata. Ошибки про отсутствующие `conv/selector metadata`, mismatch vocab или hidden size — блокер совместимости, а не повод продолжать бенчмарк.

## Smoke-конфиг

Флаги DFlash2 в llama.cpp остаются семейством `draft-dflash`; тип draft определяется его GGUF metadata. Пример для Q3:

```powershell
llama-server.exe `
  -m D:\LMStudio\models\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-MTP-UD-Q3_K_XL.gguf `
  --model-draft D:\LMStudio\models\incoai\Qwen3.6-35B-A3B-DFlash2\Qwen3.6-35B-A3B-DFlash2-Q8_0.gguf `
  --spec-type draft-dflash --spec-draft-n-min 1 --spec-draft-n-max 4 --spec-draft-ngl all `
  --fit on --fit-ctx 262144 -c 262144 -np 1 `
  -ctk q4_0 -ctv q4_0 -fa on -t 12 -b 2048 -ub 512 --jinja
```

Перед каждой серией: `nvidia-smi --lock-gpu-clocks=2800`. После серии: остановить сервер и проверить VRAM, затем `nvidia-smi --reset-gpu-clocks`.

## Честное сравнение

- Одинаковы target, CUDA/runtime commit, KV, `--fit`, context, `-np`, batch, prompt corpus, seed, temperature и GPU clock.
- Меняются только draft GGUF и подобранный `n-max`; DFlash остаётся контрольным `n=4`, DFlash2 получает sweep 2..8.
- Замерять не только TG: записывать acceptance, VRAM, prompt/decode token counts, ошибки и фактическую длину NIAH.
- Не делать вывод о качестве только из acceptance. Решение — по NIAH, coding/agentic наборам и стабильности, поскольку target верифицирует draft, но runtime/контекстные сбои остаются возможными.
