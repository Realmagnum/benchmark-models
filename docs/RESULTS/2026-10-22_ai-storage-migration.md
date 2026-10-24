# Централизация локальных моделей и runtime bundles

Дата завершения файловой миграции: 2026-10-23. Статус: **централизация файлов и активных путей завершена; provenance-аудит незавершён**.

## Выполнено

- Созданы канонические NTFS hardlink-пути для 31 848 артефактов: моделей, companions, native packs и runtime bundles (включая 27 095 файлов DFlash2 converter venv). Логическая сумма размеров — 712.03 GiB; это сумма путей, а не новый расход диска и не размер уникальных физических файлов.
- Проверено совпадение NTFS file ID для каждого source/target. SHA-256 небольших companions вычислены; остальные hashes и upstream provenance пока `pending`. File identity не заменяет проверку upstream checksum.
- Создан [catalog_models.yaml](../../catalog_models.yaml). Валидатор: [validate_ai_catalog.py](../../scripts/validate_ai_catalog.py); staging runner: [stage_ai_storage.ps1](../../scripts/stage_ai_storage.ps1); обновление consumers/evidence: [refresh_ai_catalog.py](../../scripts/refresh_ai_catalog.py).
- Launchers llama-swap для Sage, Mirai, Saluki, Bonsai, QNS и Strata используют канонические model paths. CPU-ASR/HF-ASR adapters также переведены на новые model paths. Подготовительные профили Strata IQ3 пересозданы и проверены с `D:\AI\models` и `D:\AI\runtimes`.
- Перенесён в canonical runtime store и установленный Strata engine (`D:\AI\runtimes\strata\engine`); исторический путь сохранён как junction. Runtime bundles/build outputs каталогизированы в `D:\AI\runtimes`; исходные Git/source деревья оставлены на месте.
- Виртуальное окружение конвертера DFlash2 из `benchmark-models/downloads` также вынесено в `D:\AI\runtimes\dflash2-convert-venv`; старый путь работает через junction.
- Расширена инвентаризация на LM Studio/HF, GPT-SoVITS, CosyVoice, ComfyUI, VoxCPM2, Chatterbox и VibeVoice. ComfyUI получил `extra_model_paths.yaml` с базой `D:/AI`.

## Проверка через llama-swap

Gateway: `http://127.0.0.1:9292`, v265/d1e743f. Запрос: арифметика 17+25, thinking off, streaming. Это storage smoke, не performance benchmark, tool-roundtrip или long-context validation.

| Model ID | Ответ | SSE complete | Результат |
|---|---|---|---|
| sage-a15-fast-16k | 42 | да | PASS |
| qns-small-fast-128k | 42 | да | PASS |
| mirai-single | 42 | да | PASS после исправления launcher |
| saluki-1slot-256k | 42 | да | PASS |
| strata-flash-next-64k | 42 | да | PASS, восстановление исходного GPU runtime |

Первая попытка Mirai завершилась HTTP 500: absolute Windows drive path конфликтовал с синтаксисом `FNAME:SCALE` у `--control-vector-scaled`. Исправлено рабочим каталогом `D:\AI\models\mirai-s` и относительным именем control vector; неудачный результат сохранён отдельно.

Raw evidence: `D:\AI\evidence\storage-migration-20261022\smoke`, `retry`, `restore`. Инвентарь: `D:\AI\manifests\storage-migration-inventory.json`. После тестов активный профиль — `strata`; Strata восстановлена с новым путём и успешным completion. CPU-ASR adapter восстановлен через `/upstream/vibeasr-bitnet-cpu/health`; это не транскрипционный smoke. Во время проверки замечены сторонние запросы к audio routes, поэтому для дальнейших переключений требуется повторная проверка текущей активности.

Проверки на 2026-10-23: `validate_ai_catalog.py` — 31 848 артефактов, 0 ошибок (совпадают размеры и NTFS file IDs); `llama-swap -validate` — 26 моделей, 0 peers; подготовка Strata IQ3 — artifact checks и разбор параметров engine прошли, runtime/model не запускались. ComfyUI YAML валиден. Gateway `/running` пуст; активный профиль сохранён как `strata`. Профиль не переключался и GPU-модели не загружались в этой финальной фазе. Канонический DFlash2 converter Python runtime отвечает `Python 3.12.10`; Strata engine прошёл `--help` без загрузки модели.

### Упрощение runtime-аудита — 2026-10-24

- `catalog_models.yaml` уплотнён: 524 model/non-runtime artifacts и 16 карточек runtime bundles; 31 324 детальных runtime-записей вынесены в `D:\AI\manifests\runtime-inventory.json` вне Git.
- Быстрая проверка: 524 артефакта + 90 ключевых файлов в 16 runtime bundles; таргетный `--runtime saluki` прошёл за 0,31 с. Полная проверка runtime-манифеста: 31 324 файла, 0 runtime-ошибок за 6,21 с. Полный аудит одного Saluki: 2 994 файла, 0 ошибок за 0,92 с.
- Общий проход валидатора пока завершается с ошибками каталога моделей: 5 отсутствующих путей и 37 несовпадений NTFS file ID в HF/audio cache. Это отдельные существующие расхождения; компактизация их не меняла и не исправляла.
- Для полного runtime-перечня после явного изменения bundle: `python scripts/compact_runtime_catalog.py --refresh-inventory`. Повседневная проверка не обходит runtime-деревья и не запускает `fsutil` для каждого файла.

Старые корни совместимости (включая `D:\LMStudio\models` и `D:\!Projects\models`) теперь junctions в `D:\AI\models`. Их сохранение намеренно: приложения продолжают работать, но каноническим местом данных считается только `D:\AI`. Три экспериментальных Bonsai GGUF ещё видны по старым именам в папке эксперимента как hardlinks на те же файлы, а не отдельные копии; их file IDs проверены при staging. `origin_path` в каталоге — только provenance старого расположения, тогда как `path`/`source_path` — canonical.

## Оставшиеся задачи (не блокируют централизацию)

1. Полный SHA-256 и source/revision/license audit крупных weights и packs. NTFS identity доказывает тождественность staged data, но не upstream checksum/authenticity.
2. Профильные agent tool-roundtrip и ASR/vision smoke; storage smoke не является quality/performance acceptance.
3. Проверить каждый внешний/исторический consumer по мере его использования; compatibility junctions намеренно оставлены.
4. Отдельно решить судьбу Git/source/build trees и изолированного незавершённого VibeVoice environment; не удалять их в рамках этой миграции.

Повтор `stage_ai_storage.ps1 -Apply` сохраняет новый registry candidate в `D:\AI\manifests`, не перезаписывая обогащённый реестр. При добавлении новых артефактов сначала сравнить candidate, затем проверить локальные изменения и активность gateway.
