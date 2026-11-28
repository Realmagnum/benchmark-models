# SWIFT15 — Swift 1.5 Flash-Next на RTX 4060 Ti 16 GB

Дата: 2026-10-25. Статус на продолжение 2026-10-26: running — место предоставлено, идёт загрузка. Локальных измерений Swift пока нет.

## Рабочий контракт

Цель: скачать и проверить Swift 1.5 Flash-Next, подключить отдельный ID к llama-swap и измерить полезный контекст, prefill, decode и время до правильного ответа. Источники истины: pinned HF artifacts, фактические исходники/runtime Strata, catalog_models.yaml, raw evidence. Приёмка: SHA обоих шардов совпадают; pack/tokenizer относятся к Swift; smoke/SSE/tools проходят; matched baseline/candidate измерены; assistant и исходный профиль восстановлены. Не менять клиентские defaults, не удалять веса, не обновлять движки попутно. Один тяжёлый GPU runtime одновременно. Пользователь разрешил необходимые переключения для этого эксперимента.

## Источники и интерпретация

- [Оригинальная модель](https://huggingface.co/ukisai/Swift1.5-Qwen3.8-Flash-Next).
- [Выбранный GSQ-RCO](https://huggingface.co/ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF), revision `99bb8f7f95c7aa7b24a36a7786a4f657b30f5d3d`.
- Локальные snapshots README/config/release-manifest/SHA256SUMS/LICENSE/NOTICE: `D:/AI/evidence/benchmark-models/SWIFT15/20261025-intake`.

Это производная Flash-Next, а не отдельная 27B Swift. BF16 config: qwen4_exp, 48 слоёв, native context 262144. Число параметров уточнить по GGUF metadata; пользовательское «125B» не считать установленным размером.

Заявленные автором преимущества BF16 нельзя переносить на наш IQ2_XS или трактовать как рост tok/s. Проверяем отдельно правильность, длину reasoning, decode и wall time. GPQA 17683→7823 — средние thinking tokens (-55.8%); -63.4% относится к медиане. Для Terminal-Bench автор считает total output, не только thinking; среднее output у Swift выросло. «Творческий дрейф» не подтверждён отдельным экспериментом. GPQA/LCB опубликованные результаты — сведения разработчика, не наши воспроизведённые scores.

Лицензия Swift Open License 1.0 и исходная Qwen Community License 1.0 сохранены в intake; коммерческое применение требует отдельной проверки условий. Текущая задача — локальная оценка.

## Артефакты и место

Выбор: GSQ-RCO IQ2_XS, два шарда суммарно 68152167168 bytes, без vision projector на первом этапе. IQ3_XXS = 75.97 GB; Q2_0 = 66.55 GB и experimental. Более слабый IQ1 не заменяет выбранный квант ради нехватки диска.

Цель: `D:/AI/models/hf/ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF/IQ2_XS`. Pack: `D:/AI/models/strata-packs/swift15-iq2_xs`. Использовать `tools/iq_pack.py --gguf <shard1> --out <pack>`; без --base и без --experts-bin в первом запуске. Не переиспользовать dense.bin, tokenizer, PLE или expert profile базовой Qwen. Native GGUF позволяет избежать отдельной полной копии experts.bin. Размер pack уточнить до создания; держать минимум 10 GiB запаса сверх загрузки.

На intake D: free = 46200963072 bytes (43.03 GiB); C: free = 19092451328 bytes. Полный комплект не помещается. Запрошено освобождение минимум 35 GB на D: либо другое хранилище. Не начинать заведомо неполную загрузку и не очищать чужие файлы.

## Последовательность

1. Запустить `python experiments/SWIFT15/download.py --check`, после появления места — `--download`. SHA-256 проверять потоково, неполные файлы сохранять как .part; revision фиксирована. Зарегистрировать только проверенные artifacts в catalog_models.yaml.
2. Снять GPU/RAM/commit/disk, exact engine hash/version, server.py git commit/hash, драйвер/CUDA и исходные profile/pins/running. Уточнить active requests перед переключением. Действующий Mirai single сохранить и восстановить после измерений.
3. Собрать отдельный Swift native pack/tokenizer; сохранить журнал и provenance. Проверить GGUF metadata, PLE shard по имени tensor, а не предположению о номере шарда: Swift packaging отличается от базовой Qwen. Зафиксировать bytes/SHA всех входов. Проверить поддерживаемые engine flags по --help.
4. Первый профиль: 1 slot, 65536, INT8 KV, no speculation. Начать без чужого expert-profile. Candidate llama-swap entry валидировать отдельно; применять после файлового gate и проверки управляемого lifecycle. assistant/startup pins не менять. Копия runtime JSON и YAML entry находятся в этом experiment, это подготовка, не live регистрация.
5. Smoke: 17+25=42, русский ответ, typed JSON, exact extraction, tool call с аргументами и tool-result→final. Проверить raw SSE до [DONE], непустой finish_reason, model identity, отсутствие truncation, orphan и утечки VRAM. При ошибке остановить зависимые gates.
6. Matched A/B с исходной Qwen GSQ-RCO IQ2_XS: тот же runtime/контекст/KV/resident budget/threads/sampling/seed/template effort/лимит output, оба без MTP и без refusal vectors. Профиль исходной Qwen с MTP не является контролем no-spec. AB/BA, 3 повтора, без сброса системного file cache. Фиксировать cold load, runtime PP/TG, TTFT reasoning/text, completion и reasoning tokens, end-to-end, correct/failed и VRAM/RAM/commit peak. Не делить completion на полное время под названием decode.
7. Context ladder: фактические input 8K, 32K, 60K; после gates отдельные 128K/256K allocated profiles с 120K/200K/250K input и резервом output. Считать native tokenizer + chat template + tools. Несколько needles в начале/середине/конце, связи между фактами и кодовая задача по всему документу. Для каждой ступени cold prefill и cached long-context new decode раздельно. Невыполненная ступень не считается подтверждённой.
8. Reasoning: основной режим соответствует авторскому default xhigh; проверить фактический mapping в server/template. Config defaults установленного Strata принимают none/low/medium/high, поэтому не вписывать xhigh в config вслепую. Зафиксировать rendered effort instruction. Low/medium — отдельный вторичный трек, 3 seed на фиксированных математических/кодовых заданиях; сравнивать paired correctness и thinking tokens. Одинаковый разумный output cap (32768 для reasoning quality), length/timeout считать censored, не победой по экономии токенов.
9. Качество после speed/capacity: LCB Lite 50 с замороженными IDs/revision и изолированным исполнением, BFCL subset и полный tool round-trip, MATH subset, instruction following. Отдельно задачи готового кода с тестами. Не называть эту выборку полным LCB v6, GPQA или Terminal-Bench 2.1. Основная гипотеза: меньше wall time/tokens без существенного ухудшения paired pass rate; публиковать n/ошибки и uncertainty, не объявлять эквивалентность на малой выборке.
10. MTP — отдельная оптимизация после baseline: использовать Swift-совместимый draft, проверить provenance и acceptance/quality. Не считать базовый MTP совместимым по одинаковой архитектуре. DACAN только отдельным экспериментом при доказанной поддержке Swift; не устанавливать его попутно.
11. Stability: 3 повторных long requests, cache reuse, interleaving, отмена, unload/reload. Проверить возврат VRAM и отсутствие принадлежащих эксперименту orphan processes. Восстановить исходный profile/pin/runtime, повторить короткий smoke. Сохранить отчет и обновить TASKS/RESULTS; неподтверждённое пометить partial/blocked.

## Evidence и критерии

Raw: `D:/AI/evidence/benchmark-models/SWIFT15/<run-id>`. В Git только план/manifest/source/компактный отчет. При OOM, незавершённом SSE, неверном retrieval или ошибке tools — остановка зависимых этапов, отдельный новый run после исправления; не скрывать неуспех retries. Подтверждённый максимум — максимальный фактически пройденный input, не allocated context. Результат ранжировать: устойчивый полезный контекст → скорость на длинном контексте → качество. До файлового gate бенч невозможен.

## Продолжение 2026-10-26

HF CLI общего Python имеет несовместимые typer/click зависимости. Изолированное окружение D:/AI/runtimes/hf-cli прошло обе help-команды, dependency check, dry-run двух шардов и реальную загрузку README. Xet не записывал веса; выбран download.py --ranges --workers 64 с bitmap, обновлением signed URL и итоговым SHA. Pipeline.py — воспроизводимый последовательный запуск после загрузки; он проверяет drift runtime/profile, использует отдельный no-spec baseline pack без experts.bin и оставляет большие quality suites/MTP непроверенными. При внешнем изменении gateway останавливается до GPU-переключения.

## Проверка статуса 2026-10-28

Оба GGUF-шарда скачаны в полный заявленный размер; SHA-256 обоих подтверждён downloader в `D:/AI/evidence/benchmark-models/SWIFT15/resume-20261028-083852/download.stdout.log`. В manifest gate `download` отмечен `sha256_verified`. Сетевой API llama-swap доступен, однако на момент проверки `GET /running` показывал отдельную нагрузку Sage A1.5 MiniPlus 256K, а активный профиль был `qns-s-long-256k`. Поэтому Swift pack, его регистрация в живом config и inference не выполнены; GPU-переключение отложено до освобождения стенда. Текущий config ещё не содержит Swift entries. После освобождения GPU повторно снять `/api/profiles` и `/running`, проверить engine/source drift и только затем продолжить integration gate.
