# LOOPEDQWEN4EXP — Looped-Qwen3.8-Flash-Next (адаптер поверх уже скачанной базы)

Дата: 2026-12-09. Стенд: srv-test, RTX 4060 Ti 16 GB / 64 GB RAM, Windows.

## Вопрос

Работает ли на нашем стенде рекуррентно-глубинный адаптер `alesha-pro/Looped-Qwen3.8-Flash-Next`
(`ckpt_final.safetensors`, 70.2M FP32 параметров = 0.056% базы; core [16..31] × T проходов,
coda [32..39]) поверх **уже скачанной** базы GSQ-RCO IQ2_XS (63.35 GiB), и даёт ли профиль
T=2 измеримое отличие от T=1 при одинаковом остальном стеке (один фактор за раз).

Степень готовности до этого эксперимента: веса базы — на диске (см. manifest), адаптер
скачан (268 МБ, SHA-256 совпадает с таблицей репо), движок Strata с поддержкой
`--loop-adapter` отсутствует в установленном `engine-verified` (проверено: флагов в бинарнике
нет) → собирается из форка `alesha-pro/Strata` ветка `feat/looped-qwen4exp` (commit
`d16b9bb920a`, merge "fix/loop-prefill-single-pass").

## Что НЕ входит

- Не качаем полную базу IQ3_S из «рекомендуемого кита» (83.6 GiB нового трафика) — только
  переиспользуем имеющийся IQ2_XS. Рекомендация карточки: адаптер квант-агностический runtime
  overlay, носители IQ2_XS/UD-IQ3_XXS подходят.
- Не гоним quality suites на этом этапе — только compatibility smoke (загрузка, минимальная
  генерация, формат/API) для двух профилей. Скорость/контекст — отдельный следующий шаг.
- 8K/16K/32K-профили не остаются в постоянном списке llama-swap (локальное правило): два
  новых профиля живут только на время теста, потом записи, профили, алиасы и члены routing
  group удаляются; веса/обёртки/результаты сохраняются.

## Артефакты

- Движок: `D:\AI\build\strata-looped-qwen4exp` (build tree) → исполняемый
  `D:\AI\runtimes\strata-looped-qwen4exp\engine-verified\strata.exe` (зеркалим layout
  `strata-flashnext31`).
- Адаптер: `D:\AI\models\hf\alesha-pro\Looped-Qwen3.8-Flash-Next\ckpt_final.safetensors`
  (280 990 961 B, SHA-256 `021b46c882468bd623b81a887ebd3ed2dcbc4c3a00a53e1ebb3b7c1d21230602` —
  совпадает с SCHA-таблицей карточки), `ckpt_final.json` (839 B).
- База: `D:\AI\models\strata\IQ2_XS\Qwen3.8-Flash-Next-GSQ-RCO-IQ2_XS-0000{1,2}-of-00002.gguf`
  (уже проверено `.done`-сентинелами 2026-10-13), pack `D:\AI\models\strata-packs\iq2_xs`,
  expert-profile `D:\AI\projects\Strata\data\expert-profile.bin`, mmproj
  `D:\AI\models\strata-qns\mmproj-Qwen3.8-Flash-Next-BF16.gguf` (CPU), refusal-vector
  `D:\AI\models\strata-qns\Huihui-Qwen3.8-Flash-Next-refusal-direction-r.gguf`.

## Профили (2)

1. `looped-qwen4exp-strata*1slot-iq2-xs*64k-t1` — **T=1 эталон stock: адаптер НЕ загружен (флаг `--loop-adapter` отсутствует; `num_passes=1` = выключен, zero overhead / byte-identical)**. Обязательное требование движка: при загруженном адаптере принимается только `--loop-passes >= 2` (провал `--loop-passes 1` подтверждён логом первого запуска: `loop_adapter: --loop-passes must be >= 2 (got 1)`). Без спекуляции → здесь `--spec 4` + MTP4 (`--mtp D:\AI\models\strata-mtp\rt`), один слот 65536, `--kv int8 --kv-resident 32768 --vram-reserve-mib 1600` — идентично t2 минус адаптер (один фактор: наличие overlay + T=2).
2. `looped-qwen4exp-strata*1slot-iq2-xs*64k-t2` — `--loop-adapter <ckpt_final.safetensors> --loop-passes 2`, всё остальное побайтово то же (один изменённый фактор vs t1: loop overlay включён).

Прочее: `--kv int8 --kv-resident 32768 --max-context 65536 --vram-reserve-mib 1600`,
`--prefill auto`, `--expert-cache auto`, one slot. Флаг адаптера и наличие собранного
`--loop-adapter` подтверждаются ДО тестового прогона (`strata.exe --help | findstr loop`).

## Протокол

1. Intake: манифест с SHA базы (сентинелы + ранее проверенные значения), SHA адаптера
   (совпал), runtime commit/версия, CUDA 12.8 sm_89, контекст 64k/1 слот.
2. Compatibility smoke per profile: загрузка (один короткий POST /v1/completions, 8-16
   токенов out, ISOLATED порт :18110; порт проверяется свободным, GPU занят только на время
   дыма, активный профиль не трогаем). Любая ошибка формата/фолбэк — стоп, не мерить.
3. Второй профиль — тот же harness, тот же prompt, одинаковые sampling (greedy:
   temperature 0 / top_p 1 / seed 0 — как требует «один фактор за раз»; минимальный
   max_tokens для дыма).
4. Evidence: `D:\AI\evidence\benchmark-models\LOOPEDQWEN4EXP\<run-id>\` (манифест фактических
   аргументов, лог, PID, start/end, exit code). В Git — plan/manifest/runner/отчёт.
5. Статус TASKS: planned → ready → running → partial/passed по факту прохождения дыма.
   Критерий PASS: оба профиля поднялись, дали валидный completion без fallback и не OOM за
   время дыма. Скорость НЕ публикуется как результат (только наличие).
6. После теста — удаление двух записей/профилей/алиасов/участия в swap-группе из
   config.yaml, возврат к сохранённому активному профилю (веса и wrapper остаются).