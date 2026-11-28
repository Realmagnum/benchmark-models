# QNF-Strata-UD-Q3-XXS-DFlash2-256k-1slot-UNC

Qwen3.8-Flash-Next 177B MoE для текста и изображений. Используется GGUF **Unsloth Dynamic v3.1 UD-IQ3_XXS** и один слот на 262 144 токена. Модель запускается с DFlash2, BF16 vision на CPU и проекцией направления отказа `mix-r1`. Эффект проекции на отказы на этом кванте отдельно не измерен.

## Подключение

В OpenAI API llama-swap укажите `model: QNF-Strata-UD-Q3-XXS-DFlash2-256k-1slot-UNC`. При работающем шлюзе локальная точка входа — `http://127.0.0.1:9292/v1`. Для Strata шлюз передаёт внутреннее имя `qwen3.8-flash-next-unsloth-ud-iq3_xxs`, которое распознаёт выбор DFlash2. Профиль состоит в группе GPU-моделей, которые заменяют друг друга при переключении. В движке один слот, в шлюзе один одновременный запрос к модели.

Точные аргументы, пути и переменные окружения находятся в [JSON профиля](qnf-strata-ud-q3-xxs-dflash2-256k-1slot-unc.json). Публичный ID, команда и возможности находятся в [снимке записи llama-swap](model-entry.yaml). Шлюз запускает Strata дочерним процессом на loopback и передаёт ей выбранный порт.

## Параметры

| Компонент | Настройка |
|---|---|
| Движок | Strata 0.2.10, Control и engine 0.1.56, Windows CUDA 12, GPU 0 |
| Веса | Нативный pack `packs/ud-iq3_xxs`, четыре GGUF-шарда, первый шард в `--native`. Ревизия Unsloth `d96201194f103c906994f283f504209dc8d2a10c` |
| Слот и контекст | `parallel: 1`, `--max-context 262144`, INT8 KV, `--kv-resident 20480`, `fit_max_tokens: false` |
| Кэш экспертов | Стартовый профиль `expert-profile.bin`, `--expert-cache auto --resident-budget-gib 40 --adapt-async 1`. Значение 40 задаёт верхнюю границу, фактическое выделение зависит от RAM и Windows commit |
| Префилл и VRAM | `--prefill auto:16384 --vram-reserve-mib 1536`. В замере на 250K план выбрал блок 11 008 токенов |
| Чтение и сессии | `--ple-io direct --conversation-cache-mib 0`. Этот флаг отключает отдельное хранение отложенных диалогов, штатные checkpoints префикса остаются доступными |
| DFlash2 | Q4_0 с Q4_0-селектором, `--spec 6 --draft-conf 0.65 --draft-fallback none`, `draft_vocab_cyrillic.bin`, штатный suffix lookup |
| Vision | Отдельный `strata-vision.exe`, `mmproj-BF16.gguf`, CPU, 6 потоков, лимит 300 токенов изображения |
| Вектор | `qwen38-flashnext-refusal-mix-r1.gguf:1.0`, `project`, `per-layer`, слои 1–47. SHA-256 `82902362c1e9207a2da158ea678ba9d78f9821070d912f15d98efe41ef5fdc86` |
| Окружение | `STRATA_HC_Q8=1`, `STRATA_ROUTE_TAIL_SKIP=7`, `STRATA_NO_LARGEPAGES=1`. Tail skip пропускает часть низкоранговых экспертов при промахах и может менять ответ |

## Проверки на RTX 4060 Ti 16 ГБ

- **Проверка через llama-swap.** Временный локальный шлюз выдал публичный ID в `/v1/models`. Запрос изображения через `/v1/chat/completions` вернул `VISION 7392; left: red square, right: blue circle` и завершился полным SSE. Движок подтвердил CPU vision, DFlash2 и проекцию на слоях 1–47, фактически закрепилось 39,73 ГиБ.

- **Запрошенный budget40 с vision и вектором.** Контрольное изображение распознано. В отдельном стендовом запуске закрепилось 39,63 ГиБ. После изображения осталось 1,20 ГиБ Windows commit, и тестовый порог остановил длинную проверку до подачи запроса.
- **Budget36 с теми же vision и вектором.** На идентичном свежем кодовом входе 249 925 токенов получено 57,7 ток/с генерации. Мультимодальный вход 250 035 токенов вернул 5/5 чисел, текст и обе фигуры.
- **Budget35 с теми же vision и вектором.** Получено 57,0 ток/с на том же коде. Пройден мультимодальный вход 250 035 токенов, минимум измеренного commit 2,86 ГиБ. В отдельной короткой сессии с резервом VRAM 1 280 МиБ пройден OCR 20/20.
- **Текстовый контроль budget40.** 66,1 ток/с на том же коде. Этот замер относится к запуску без vision и проекции.

На текущем профиле задан запрошенный budget40. Длинный мультимодальный результат относится к budget35 и budget36. При повторяющейся нехватке commit проверенной отправной точкой для этого же профиля служит значение 35.

[Локальные замеры и журналы](<D:/!Projects/benchmark-models/docs/RESULTS/2026-11-07_FLASHNEXT31-unsloth-optimization.md>) · [Сырые результаты](<D:/AI/evidence/benchmark-models/FLASHNEXT31/ud-iq3-xxs-context/budget40-vision-solo-20261107-170420>)

## Источники

- [Unsloth UD-IQ3_XXS на закреплённой ревизии](https://huggingface.co/unsloth/Qwen3.8-Flash-Next-GGUF/tree/d96201194f103c906994f283f504209dc8d2a10c/UD-IQ3_XXS)
- [Релиз Strata 0.2.10](https://github.com/Niko1221/Strata/releases/tag/v0.2.10)
- [DFlash2 на закреплённой ревизии](https://huggingface.co/incoai/Qwen3.8-Flash-Next-DFlash2/tree/a22a1744e85c17364dcc54a6a420af7135d4c7f6)
- [Рецепт и вектор mix-r1](https://github.com/alesha-pro/qwen38-flashnext-strata-4x3090#refusal-vector)
