# INKLING2 — Inkling-2-Mini GSQ-RCO IQ3_S на RTX 4060 Ti 16 GB

Дата: 2026-11-29. Хост: `srv-test` (Windows, RTX 4060 Ti 16 GB / ~64 GB RAM).

## Вопрос и гипотеза

**Вопрос:** какой максимальный устойчивый полезный контекст и какая скорость prefill/decode достигаются на `Inkling-2-Mini-GSQ-RCO-IQ3_S` на 16 GB GPU при запуске через `maya-ik2`, и как на это влияют DSpark, runtime refusal ablation и tiering экспертов между VRAM и RAM?

**Гипотеза:** движок v1.1.84 с FP8 KV и оффлоу-путём (`IK2_OFF`/`IK2_LANE`) позволяет запустить IQ3_S на 16 GB; конфигурации на 262K требуют уступок (меньше KV, оффлоу экспертов), поэтому максимум полезного контекста на этом стенде может быть ниже 262K, заявленных в карте модели для 24 GB.

**Приоритет метрик (по методике):** 1) максимальный устойчивый полезный контекст с подтверждённой retrieval; 2) скорость нового decode на коротком и реально заполненном длинном контексте (отдельно prefill/TTFT); 3) качество. `--max-context` сам по себе НЕ считается доказательством заполнения.

## Входы (фиксируются до запуска)

- Модель: `alesha-pro/Inkling-2-Mini-GSQ-RCO-Uncensored-GGUF`, файл `Inkling-2-Mini-GSQ-RCO-IQ3_S.gguf`; revision зафиксировать по `sha` API и SHA-256 локального файла. Архитектура `inkling2_loop` (llama.cpp/llama-server не пригоден).
- Доп. артефакты: `dspark-Inkling-2-Mini-Q8_0.gguf`, `refusal-directions/Inkling-2-Mini-GSQ-RCO-IQ3_S-refusal-direction.gguf`, `tokenizer/*`, конфиг IQ3_S из пака.
- Runtime: `maya-ik2` из `alesha-pro/maya-inkling-mini` (Project Maya v1.1.84), CUDA-сборка под `sm_89`, CUDA 12.8 / MSVC; зафиксировать git commit, version output и SHA-256 exe в manifest.
- KV: `IK2_KV=fp8` (16 KB/токен) как основной режим; `f16` — только если останется время после основных замеров.
- Один ID `INKLING2`, один runner, raw evidence в `D:\AI\evidence\benchmark-models\INKLING2\<run-id>`.

## Гейты (порядок обязателен)

1. **Intake:** скачать артефакты в `D:\AI\models`, проверить размеры/SHA-256/revision; собрать движок, сохранить build receipt. Проверить свободные VRAM/RAM/порт, записать точные версии. Не запускать несколько тяжёлых GPU-процессов одновременно.
2. **Compatibility smoke:** загрузка модели, короткая генерация через `/v1/chat/completions`, проверка chat template (`reasoning_effort: none`), streaming usage, переключателя `ablate`. Любой mismatch/OOM/fallback — stop, скорость не публикуется.
3. **Baseline speed (короткий):** минимум 3 повтора короткого prompt (~128–256 токенов), greedy, отдельно decode t/s, prefill, TTFT, cold load, peak VRAM/RAM. Два варианта: без DSpark и с DSpark (одинаковый контекст/эффект). Отдельно `--ablate on/off` как дополнительный фактор, не смешивать с остальными.
4. **Лестница контекста:** [1K, 4K, 16K, 32K, 64K, 96K, 128K, 192K, 262K] — фактические prompt tokens по `usage`, уникальный соль-префикс против cache reuse; на каждой точке проверка NIAH-факта в начале/середине/конце и запись decode после заполнения. Прекратить при первом OOM/таймауте/ошибке, зафиксировать последний успешный уровень как `max_stable`.
5. **Капасити/стабильность:** повтор последнего успешного уровня (2–3 запроса), peak memory, failures. Конкурентность `--parallel` — отдельный этап, только если дойдёт очередь.
6. **Отчёт:** manifest + summary.json + компактный report с областью применимости; status в `TASKS.md`, ссылка в `RESULTS/README.md`.

## Управление факторами

Меняется один фактор за раз, порядок запусков чередуется (baseline → candidate → baseline). Держать постоянными: модель/runtime, KV, `--max-context` (для сравнения скорости) или явно объявить его изменяемой переменной (для лестницы), `--chunk`, sampling (`temperature=0`, `reasoning_effort=none`), output budget, prompt set, GPU clocks, число повторов.

## Стоп-условия и безопасность

- До старта записать и остановить только чужой процесс по согласованию: `strata.exe` PID 43340, запущен 2026-11-29 18:35, VRAM 14406 MiB, полный command line сохранён в evidence. После теста сервис не перезапускать без явной просьбы.
- Не завершать процессы по имени; только PID собственного runner. Не трогать production/gateway.
- Если OOM/ошибка на точке лестницы — не повторять бесконечно; записать failures и перейти к следующему конфигу.
- Итог `partial`, если любой заявленный gate не проведён.
