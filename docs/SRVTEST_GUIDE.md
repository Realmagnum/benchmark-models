# Регламент запусков на srv-test

Это operational safety checklist, не каталог текущих версий и не источник универсальных model flags. Методика — [`METHODOLOGY.md`](METHODOLOGY.md), новый run — [`EXPERIMENT_WORKFLOW.md`](EXPERIMENT_WORKFLOW.md), точные model/runtime пути — `catalog_models.yaml` и [`runtimes/README.md`](runtimes/README.md).

## До запуска

1. Прочитать план/manifest и его stop gates; убедиться, что model и runtime берутся из `D:\AI`.
2. Снять read-only состояние машины: host/OS, GPU/driver/CUDA, свободную RAM/VRAM/disk, активный профиль и GPU-процессы. Не выгружать модели и не менять служебный профиль без разрешения в плане.
3. Проверить, что требуемый port свободен и runner нацелен на точный runtime/model ID, а не на `assistant`/другой стабильный alias, если задача требует explicit ID.
4. Записать точную команду, time, model/draft hashes и runtime version до старта. Удалить из записей токены, credentials и иные секреты.
5. Если измерение требует GPU-clock lock, сначала сохранить исходное состояние и использовать одну политику для обеих сторон. После теста восстановить штатный режим и убедиться, что только собственный процесс завершён.

## Во время и после

- Запускать только один тяжёлый GPU тест одновременно. Проверять readiness и actual generated/prompt tokens; не считать открытый порт или выделенный context PASS.
- Сохранять stdout/stderr, exit code, cold-load, TTFT, PP/decode, timings, peak VRAM/RAM и каждый failure в `D:\AI\evidence\benchmark-models\<ID>\<run-id>`.
- Не глушить логи и не завершать процессы по общему имени. Останавливать только PID, который создал данный runner, и подтверждать shutdown.
- После завершения восстановить прежний профиль/процессы, сбросить временную частоту GPU и проверить live endpoint. Публиковать статус `partial`, если любой заявленный gate не проведён.

## Текущесть и legacy

Хост ранее зафиксирован как Windows `srv-test`, RTX 4060 Ti 16 GB, 64 GB RAM; проверяй фактическое железо, драйвер, CUDA, свободную память и active runtime непосредственно перед каждым сравнением. Исторические заметки о CUDA 12.8, портах 8095/18110, `-ngl 99`, `MTP n3` и `DFlash n4` не являются текущими defaults и не взаимозаменяемы между профилями. Старые команды с `D:\LMStudio\models`, `archive_legacy/` или project-local runtime paths годятся только для реконструкции своего датированного исторического запуска; новые запускать по canonical paths из `D:\AI`.
