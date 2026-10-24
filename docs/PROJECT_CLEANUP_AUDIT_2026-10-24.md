# Аудит порядка benchmark-models — 2026-10-24

## Рабочий контракт

- **Цель:** убрать конфликтующие точки входа и не плодить копии экспериментов/артефактов; сохранить историю и воспроизводимость.
- **Источники:** `README.md`, `AGENTS.md`, `docs/METHODOLOGY.md`, `docs/SRVTEST_GUIDE.md`, `docs/RIG.md`, `docs/TASKS.md`, `docs/FINDINGS.md`, `docs/RESULTS/README.md`, текущий `scripts/evaluate_model.py`, `.gitignore`, `.githooks/pre-commit`.
- **Границы:** не удалять исторические отчёты, raw evidence, runtime/source trees или модельные данные до проверки ссылок, файловой идентичности и потребителей. Публичные пути сохранять.
- **Критерии:** один актуальный протокол новых тестов; новые эксперименты имеют единственный ID, план/manifest, runner, evidence и report links; модели/runtime/raw logs вне Git в `D:\AI`; старые данные чётко помечены историческими.

## Подтверждённые наблюдения

1. В Git 614 файлов на branch audit: 323 под `scripts/`, 124 под `downloads/`, 75 под `docs/`, 55 под `benchmark/`; расширения показывают 231 log, 113 Python scripts, 76 Markdown и 40 JSON. Большие веса и build trees не попали в Git, однако в рабочей папке всё ещё есть игнорируемые `runtime-ik`, `runtime-ik-fresh`, `runtime-mainline`, `runtime-mirai`, `runtime-tq3`, `src-llama`, `third_party`.
2. Для пяти project-local runtime roots одноимённые каталоги существуют в `D:\AI\runtimes`; для части локальных Git-клонов записаны разные HEAD. Это **не доказывает идентичность или устаревание**: сравнение деревьев, локальных изменений и потребителей ещё не выполнено. `third_party` отдельного canonical counterpart не показал.
3. Корневой README уже описывает текущий Mirai S, но далее предлагает проверять модели в `D:\LMStudio\models`; METHODOLOGY, RIG и DFlash2 notes также содержат устаревшие model roots, старые CUDA/runtime defaults и активные команды. Снимки и даты исторических отчётов корректны как история, но их команды нельзя считать текущими.
4. `docs/METHODOLOGY.md` и `docs/SRVTEST_GUIDE.md` дублируют профили, причём раздают универсальные значения `MTP n3`, `DFlash n4`, CUDA 12.8 и `-ngl`/fit, тогда как отчёты доказывают зависимость от target, runtime, context и workload.
5. Основной runner, `scripts/evaluate_model.py`, по факту является грубым smoke: не сохраняет результаты/evidence, скрывает server logs, принимает тесты без строгого exit gate, формирует короткий синтетический needle check, затем запускает `llama-bench` с `-ngl 99` независимо от флагов серверного запуска. Его измерение не matched к server configuration; использовать как сравнительный benchmark нельзя до переработки.
6. `benchmark/` содержит 55 файлов и отчёт от 2026-07-08 с отдельными Linux-путями `/run/media/...`; README называет его исторической панелью. Ссылок на его сценарии из текущих README/docs/scripts не найдено; ссылки внутри legacy-папки ведут на её собственные исторические CSV/log. До перемещения/архивации всё равно нужно сверить Git history и возможных внешних потребителей.
7. Текущие шаблоны отчёта не требуют model/runtime SHA, фактических prompt tokens, prefill vs long-context decode, cold-load, повторов, VRAM/RAM peak, failures и явного статуса качества/стабильности. Индекс результатов содержит временные формулировки и статусный текст, который нужно периодически сверять с `TASKS.md`.
8. `.gitignore` исключает веса/runtimes/часть downloads, а pre-commit hook блокирует файлы >25 MiB. Это не предотвращает попадание небольших raw logs/сводок в произвольные папки, повторный runner с копиями и stale active docs.

## Уже введённые правила

Новый [`EXPERIMENT_WORKFLOW.md`](EXPERIMENT_WORKFLOW.md) задаёт единый жизненный цикл, evidence root и gates; [`experiment-manifest.yaml`](../templates/experiment-manifest.yaml) фиксирует входы и матрицу запуска. Новые задачи должны следовать им. Это не переносит автоматически старые 614 файлов и не удаляет локальные runtime/source copies.

В этой волне согласованы README, active methodology, rig/SRVTest guides, report template и экспериментальный индекс; `TASKS.md` снова отражает фактические статусы C15–C18, а повторяющиеся планы закрытых C15/C16/C18 заменены краткими карточками со ссылками на результаты. Локальные копии и legacy-файлы не перемещались и не удалялись.

## Безопасные следующие волны

1. **Runner — следующий приоритет:** `evaluate_model.py` оставлен только как smoke; для сравнения нужен отдельный matched runner с exact server flags, persisted manifest/evidence, строгими pass/fail gates и отдельными prefill/short decode/long-context decode метриками.
2. **Legacy `benchmark/`:** сохранить публичные пути; отдельно проверить Git history, значения outputs и внешних consumers. Архивировать только после переноса/проверки единственного evidence и обновления ссылок.
3. **Ignored runtime trees:** для каждого project-local clone записать Git HEAD, изменения/неотслеживаемые файлы, hashes ключевых executables, canonical counterpart и consumer hits. Сначала recoverable move в `D:\AI` по согласованной классификации, затем smoke, затем очистка; source-only changes не терять.
4. **Защита от регрессии:** усилить pre-commit для новых запрещённых путей/raw logs и добавить быстрый docs-link/catalog consistency check. Текущий hook блокирует только файлы больше 25 MiB и не обеспечивает эти правила.

## Критерии архивации, не удаления

Исторические benchmarks остаются доступны и явно помечены, если их значения/протокол полезны для трассировки. Удалять можно только regenerable cache/build/temp, доказанную byte-identical копию с сохранённым canonical source и файл без потребителя/ссылки. Во всех остальных случаях — archive/move и ссылка, а не потеря evidence.
