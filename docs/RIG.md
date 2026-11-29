# Тестовый стенд и совместимость

## Учётная карточка стенда

В benchmark-отчётах стенд обозначен как `srv-test`: Windows, NVIDIA RTX 4060 Ti 16 GB (Ada/sm_89), системная RAM 64 GB. Это recorded baseline из предыдущих запусков, а не live telemetry: перед каждым бенчмарком сверять OS/build, CPU, GPU/driver, CUDA и свободные ресурсы, записывать их в run manifest.

## Канонические roots

- Model weights и tokenizer/draft: `D:\AI\models`; использовать точный относительный путь и ID из [`catalog_models.yaml`](../catalog_models.yaml).
- Runtime source/build/executable: `D:\AI\runtimes`; версии и требования к восстановлению — [`runtimes/README.md`](runtimes/README.md).
- Raw evidence: `D:\AI\evidence\benchmark-models\<ID>\<run-id>`.
- Исторические project-local `runtime-*`, `src-llama` и `D:\LMStudio\models` пути не использовать для новых запусков. Они требуют отдельно проверенного migration/consumer status.

## Compatibility notes

| Artifact / feature | Проверяемая совместимость | Правило |
|---|---|---|
| Обычные GGUF и mainline llama.cpp | Поддержка зависит от архитектуры и даты runtime | Сохраняй commit и executable hash; не выводи поддержку только из имени модели |
| IQ4_KS / IQ4_KT и KS/KT family | ik_llama runtime | Нужны оригинальные совместимые кванты; сравнение с mainline не является runtime-only A/B |
| TQ3_4S / `tq3_0` KV | turbo-tan fork согласно исторической проверке | До использования проверь текущий `ggml.h` и конкретный build; не переносить старую таблицу типов на новый fork |
| MTP / DFlash / DFlash2 | Target- и runtime-specific | Проверить loader/help, точные draft metadata, smoke acceptance и quality/context gates; `n-max` не универсален |
| Vision | Нужен совместимый mmproj и шаблон | Фиксировать projector ID и offload; иначе сравнение неполное |

Ссылки на runtime folders и version receipts — в `docs/runtimes/README.md`; конкретный обоснованный выбор — в отчёте, а не в этой compatibility table.

## Известные ловушки

- Контекст, число слотов, KV типы и `--fit` должны соответствовать одной конфигурации; не задавать одновременно несовместимые ручной `-ngl` и `--fit`.
- Ready/health/startup не доказывают успешно заполненный контекст, длительный prefill или стабильный decode.
- Host GPU memory в простое и в нагрузке различаются. Снимай idle и peak VRAM, не запускай параллельно второй тяжёлый GPU benchmark.
- Для оценки новых build flags сверяй `--help` точного runtime; старые отчёты хранят исторические версии и команды.
- Пути и команды из `archive_legacy/`, архивной Linux-панели `archive_legacy/benchmark-panel/` и архивных отчётов воспроизводят только соответствующие старые запуски; их нельзя запускать как текущий profile без перепроверки.
