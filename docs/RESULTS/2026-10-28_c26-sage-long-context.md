# C26: Sage MiniPlus — ступени 150K и 192K

2026-10-28, текущий стенд i5-12500 / RTX 4060 Ti 16GB / 64GB RAM. Точный GGUF, runtime b11887 / 6050b467c и SHA совпадают с [первичным прогоном](2026-10-26_c26-sage-apex-intake.md).

Один последовательный запрос на ступень. MTP2, Q4_0 KV, fit target 768 MiB, один slot, temperature 0, seed42, thinking off, cache_prompt=false. Allocation 163840 / 196608; вход около 150000 / 192000 токенов. Предельные 262144 не проверялись.

В один запрос включены три записи с новыми значениями на позициях около 0%, 50%, 95% входа. Требуется первая строка с точным JSON и затем свободная генерация рекомендаций по backup; лимит ответа 512 токенов. Проверяется JSON, полный SSE и native engine timings. Это синтетическое retrieval и генерация, не полный long-context reasoning benchmark. В обоих ответах значения всех ключей верны, но JSON многострочный, поэтому исходный strict-format verdict false сохранён. Дополнительная оценка значений хранится отдельно и не отменяет нарушение формата. Native cache_n=0; server log truncated=0 в обоих случаях. Prefill занял 135.15 / 192.47 s, MTP acceptance 288/446 и 288/444.

| Вход, токены | Prefill ток/с | TTFT с loader, с | Выход, токены | Decode ток/с | Значения / однострочный формат | SSE DONE |
|---:|---:|---:|---:|---:|---|---|
| 150047 | 1110.2 | 168.8 | 512 | 35.3 | True / False | True |
| 192077 | 998.0 | 204.4 | 512 | 32.1 | True / False | True |

Минимум доступной RAM в 10-секундных снимках: 34.5 GiB; максимум Windows commit: 40.7 GiB. Raw GPU snapshots и page-input counters сохранены; page-input включает чтение memory-mapped GGUF и сам по себе не доказывает pagefile thrashing. Снимки не гарантируют захват мгновенных пиков.

Wrapper D:\!Projects\llama-swap\profiles\run-sage-apex.ps1 разрешает два новых allocation; в config добавлены экспериментальные маршруты *160k и *192k. Стартовый и активный профиль сохранены. До теста был загружен Strata IQ3_XXS 256K; проверка idle предшествовала его unload, VRAM вернулась до 643MiB перед загрузкой Sage. После теста прежний runtime восстановлен: state ready, completion вернул 42; активный профиль qns-s-long-256k сохранён. Старый KV cache восстановить нельзя.

Во время подготовки первый вариант конфига не запустил шлюз из-за неверного размещения двух записей. Исправлено до инференса; исходный config backup сохранён. Неудачный HTTP connect в raw evidence — следствие перезапуска, не ошибка Sage inference.

Источник: [probe.py](../../experiments/C26/probe.py), команды `--lines 16660/21330 --tokens 512 --retrieval-explain --output-dir D:\AI\evidence\benchmark-models\C26\20261028`; соответствующие model IDs в raw JSON. Raw evidence: D:\AI\evidence\benchmark-models\C26\20261028. Бэкап конфига: D:\!Projects\llama-swap\backups\c26-long-20261028. Полный C26, нагрузочная стабильность и 256K остаются открытыми.

Минимальный свободный VRAM в 10-секундных снимках Sage: 741 MiB.
