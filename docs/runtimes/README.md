# Локальные runtime bundles

Канонические веса и runtime bundles размещаются в `D:\AI`. Реестр: [catalog_models.yaml](../../catalog_models.yaml). Код, DLL, веса и build trees в этот каталог документации не копировать.

Этот документ содержит рецепты и исторические сведения о миграции, а не гарантированно текущие привязки профилей. Для отслеживания обновлений и сверки с действующими профилями начните с [runtime watch](watch/README.md).

## Проверка каталога

По умолчанию `python scripts/validate_ai_catalog.py` проверяет записи моделей и ключевые исполняемые файлы каждого runtime bundle. Он не обходит каталоги рантаймов рекурсивно и не запускает `fsutil` для каждого файла; идентификатор NTFS сверяется через файловую метаинформацию процесса. Это быстрая проверка после обычных изменений.

- Только один runtime: `python scripts/validate_ai_catalog.py --runtime runtime-mainline` (значение — ID из `catalog_models.yaml`).
- Полный аудит всех runtime-файлов по `D:\AI\manifests\runtime-inventory.json`: `python scripts/validate_ai_catalog.py --deep`.
- Обновить полный runtime-манифест после установки/пересборки: `python scripts/compact_runtime_catalog.py --refresh-inventory`. Эта отдельная команда обходит только перечисленные в реестре runtime-корни; не запускается быстрым валидатором.

`catalog_models.yaml` хранит краткие сведения о runtime-корнях и контрольных файлах. Полный список файлов и их размеры/NTFS IDs находится вне репозитория в `D:\AI\manifests\runtime-inventory.json`.

## Sage: mainline llama.cpp CUDA 12.4

- Upstream: https://github.com/ggml-org/llama.cpp
- Локальный bundle: `D:\AI\runtimes\llama-swap\llama-b11815-cuda12.4`.
- Проверенная команда `llama-server.exe --version`: build 11815, commit `7170cad4d`, Clang 20.1.8 Windows x86_64.
- Скачать Windows CUDA release bundle соответствующей версии с upstream Releases. Сохранить source URL и checksum из release metadata в `D:\AI\manifests`; не брать случайную новую сборку вместо указанной.
- При сборке из исходников checkout указанного commit, CMake с `GGML_CUDA=ON`, `CMAKE_CUDA_ARCHITECTURES=89`; зафиксировать точную CUDA/toolchain и полный build command. Это рецепт будущей сборки, не утверждение, что локальный bundle был собран здесь.
- Sage требует поддержки Qwen3.5 MoE и native MTP; текущий launcher задаёт `draft-mtp`, n2, flash attention, q4 KV и частичный GPU offload. Изменение storage не меняет параметры бенча.

## Mirai / Saluki: Mirai S ADA

- Upstream: https://github.com/professorpalmer/mirai-s-ada
- Локальный bundle: `D:\AI\runtimes\mirai-s`.
- Проверенная версия: build 10795, commit `9b28b6057`, MSVC 19.44.35228.0 Windows AMD64.
- Для воспроизведения получить upstream вместе с engine submodule и собрать `llama-server` с CUDA sm_89; авторские tooling/build scripts и provenance читать в checkout исходного проекта. Commit родительского repository и submodule фиксировать отдельно.
- Runtime реализует tiered KV и специфические Mirai flags; mainline executable не является взаимозаменяемой заменой.
- Launchers: `D:\!Projects\llama-swap\profiles\run-mirai.ps1`, `run-saluki.ps1`. Templates остаются в профильных source projects; веса и runtime — в `D:\AI`.

## Остальные runtime

Канонические runtime bundle/build-output корни в `D:\AI\runtimes`:

- `runtime-mainline`, `runtime-mirai`, `runtime-ik`, `runtime-ik-fresh`, `runtime-tq3`, `runtime-prism-b10709-cuda`, `src-llama`;
- `dflash2-convert-venv` (Python build environment for converter utilities; not an inference engine);
- `llama-swap\llama-b11815-cuda12.4`, `llama-swap-experiments\bonsai2-20261020`, `llama-swap-experiments\bonsai2-dual-20261020`;
- `mirai-s`, `saluki\ninfer`, `strata\build`, `strata\engine`, `strata-qns\build-win-pinned`, `legacy-llama`, `legacy-llama-new`.

В перечисленных каталогах `llama-server --version`/CUDA init проверялись без загрузки модели (результаты и commit IDs записаны в ходе миграции). Отдельный installed Strata executable теперь находится в `D:\AI\runtimes\strata\engine\strata.exe`; IQ3 profile generator указывает туда. Для Strata-QNS, Bonsai, NInfer и audio source/build environments ещё нужны отдельные воспроизводимые build receipts и полноценные model-specific проверки. Наличие собранного runtime не означает успешный инференс.

Legacy bundles `D:\llama.cpp` и `D:\llama.cpp.new` имеют канонические hardlink-пути в `D:\AI\runtimes`; совместимость с текущими моделями заново не проверялась. Source/Git trees оставлены в исходных папках и не считаются runtime storage.

Все созданные hardlink проверяются по NTFS file ID. SHA-256, если ещё не вычислен, явно остаётся `pending`. Совпадение file ID доказывает, что два пути указывают на один физический файл; оно не подтверждает соответствие upstream checksum.
