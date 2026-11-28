# C26: Sage MiniPlus 256K — ёмкость и длительный прогон

2026-10-28. Запрос пользователя: проверить 256K и длительную стабильность после [ступеней 150K/192K](2026-10-28_c26-sage-long-context.md).

## Условия

i5-12500 / RTX 4060 Ti 16GB / 64GB RAM, driver 610.88; GPU clocks/power не менялись. GGUF APEX-I MiniPlus V2.1, SHA256 70af13c8e8914d79fe217b68f40879a07dfe8c2a1cb88e6d0de13af17f329842, native qwen35moe.context_length=262144. llama.cpp b11887 / 6050b467c, Q4_0 KV, MTP n2, fit on / target 768 MiB, один inference slot. Thinking off, seed42, temperature0. Из-за fit есть CPU tensor overrides; full-GPU не заявляется.

Три независимых длинных входа с разными nonce и значениями пяти записей на позициях около 0/25/50/75/95%. В начале ответа требуется точный JSON с этими значениями, затем свободное написание подробного руководства. Ключи проверяются программно. Это синтетический sparse retrieval, не полный long-context reasoning benchmark. Fresh cache_n=0; OS file cache между запросами не очищался.

После трёх входов продолжена последняя длинная беседа с передачей исходного входа и ответа обратно. Затем два одновременных HTTP-клиента проверяют обслуживание/очередь одного inference slot. HTTP concurrency не считается двумя одновременными inference slots.

## Результаты

Нагрузка: **20.8 мин**, 6 завершённых запросов; minimum 20 min: True. Transport errors: 0; retrieval failures: []. Один и тот же PID: True (1628 → 1628). Ответы двух клиентов после нагрузки: ['42', '42'].

| Запрос | Вход total | Cache hit | PP новых ток/с | TTFT, с | Выход | TG, ток/с | Значения exact |
|---|---:|---:|---:|---:|---:|---:|---|
| fresh-1 | 250016 | 0 | 765.6 | 343.6 | 1024 | 24.7 | True |
| fresh-2 | 260096 | 0 | 776.1 | 336.5 | 1024 | 24.8 | True |
| fresh-3 | 255056 | 0 | 805.5 | 317.7 | 4096 | 25.5 | True |
| long-followup | 259182 | 259151 | 76.5 | 0.9 | 81 | 24.6 | True |
| queue-0 | 20 | 0 | 153.7 | 1.2 | 3 | 54.0 | None |
| queue-1 | 20 | 0 | 75.1 | 1.0 | 3 | 53.1 | None |

TTFT первого запроса включает cold load. Total input = native prompt_n + cache_n; native PP относится только к вычисленной части. Для длинных руководств finish_reason=length ожидаем: достигнут установленный output cap, не заявляется полный ответ на просьбу о 10000 словах. Все SSE завершены DONE с finish_reason. Server truncation values: ['0'].

## Память и предел вывода

10-секундные снимки: GPU максимум 15332 MiB, минимум свободной VRAM 778 MiB; минимум доступной RAM 29.8 GiB; максимум Windows commit 42.9 GiB. Это наблюдаемые снимки, не гарантия захвата мгновенного пика; системная RAM/commit включают фоновые процессы. В resources.jsonl сохранены время, GPU power/temp, RAM и commit. Если процесс/PID и VRAM стабильны, это свидетельство ограниченного прогона, не доказательство отсутствия любой утечки.

Allocation 262144 подтверждён в native server init. Вход намеренно меньше окна: оставлено место под generation, в том числе 4096 tokens в одном запросе. Нельзя приписывать этому проверенные 262144 input плюс ответ. Работоспособность проверена при данных параметрах и синтетической нагрузке; 24/7, несколько inference slots, реальные сложные agent/coding workloads, vision и reasoning-on этим прогоном не подтверждены. Предыдущие ошибки арифметики/merge_ranges в [quality smoke](2026-10-26_c26-sage-apex-intake.md) остаются в силе.

## Конфиг, lifecycle и воспроизводимость

Добавлен маршрут sage-a1.5-llama.cpp*mtp2-1slot-apex-miniplus*256k; короткие 8K/16K/32K не возвращались. Активный и startup profile qns-s-long-256k сохранены. Исходный config и состояние: D:\!Projects\llama-swap\backups\c26-256k-20261028 и state-before.json. Прежний загруженный Strata IQ3_XXS 256K восстановлен: state ready, completion вернул 42. Активный профиль совпадает с исходным qns-s-long-256k. Старый KV cache невосстановим.

Источник: [stability.py](../../experiments/C26/stability.py), [manifest](../../experiments/C26/manifest.yaml). Команда: python experiments/C26/stability.py --model "sage-a1.5-llama.cpp*mtp2-1slot-apex-miniplus*256k" --output-dir "D:\AI\evidence\benchmark-models\C26\20261028-256k" --minimum-seconds 1200.

Raw evidence: D:\AI\evidence\benchmark-models\C26\20261028-256k — полные synthetic requests, SSE, ответы, expected values, timings, progress, resources, summary и native server log. Ни weights, ни raw evidence не добавляются в Git. Полный план C26 остаётся running.
