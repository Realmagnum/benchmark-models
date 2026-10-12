# Методология и регламент тестирования LLM на SRV-test

> Базовый регламент для прежних CUDA 12.8 профилей. Флаги и оптимум драфта не универсальны: сверять модель/runtime и [отчёты](RESULTS/README.md). Выбранный Mirai-профиль описан отдельно в корневом README и C24.

## 1. Среда и рантаймы
- **Хост**: Windows SRV-test.
- **GPU**: NVIDIA GeForce RTX 4060 Ti 16 GB (Ada, sm_89).
- **CUDA**: 12.8 (nvcc 12.8 быстрее 13.2 на архитектуре Ada).
- **Путь к сборкам**: `D:\!Projects\benchmark-models\runtime-*`.
  - `runtime-mainline\build-cu12`: ggml-org/llama.cpp (рекомендуется по умолчанию; стандартные K-кванты, MTP, DFlash).
  - `runtime-tq3\build-cu12`: turbo-tan/llama.cpp-tq3 (для TQ3_4S и tq3_0 KV-кэша).
  - `runtime-ik\build-cu12`: ikawrakow/ik_llama.cpp (для IQ4_KS/IQ4_KT).

## 2. Подготовка и запуск
- Перед замерами обязательно фиксировать частоту GPU во избежание троттлинга / энергосбережения:
  ```bash
  nvidia-smi --lock-gpu-clocks=2800
  ```
- Сброс после тестов:
  ```bash
  nvidia-smi --reset-gpu-clocks
  ```
- Окружение:
  ```bash
  export PATH="C:/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.8/bin:$PATH"
  ```

## 3. Флаги инференса
- **Контекст и кэш**:
  `-np 1 -fa on -ctk q4_0 -ctv q4_0 -t 12 -b 2048 -ub 512`
- **Модели, выходящие за VRAM 16 GB**:
  - Использовать строго `--fit on` (опционально `--fit-ctx <N>`).
  - **НЕ использовать** ручной `-ngl 99` или `-ngl 999` вместе с `--fit`: это заставляет llama.cpp выгружать MoE-эксперты в RAM, сбрасывая скорость до 10-11 t/s.
- **Спекулятивное декодирование**:
  - **MTP**: `--spec-type draft-mtp --spec-draft-n-min 1 --spec-draft-n-max 3` (оптимум `n-max=3`).
  - **DFlash**: `--model-draft <dflash.gguf> --spec-type draft-dflash --spec-draft-n-max 4 --spec-draft-ngl all` (оптимум `n-max=4`).

## 4. Набор задач (Battery)
1. **QA** (русский и английский язык).
2. **Математические задачи и код**.
3. **JSON / Structured Output**.
4. **Tool calling** (включая мульти-параметрические вызовы).
5. **Long-context retrieval** (NIAH и тесты на литературном корпусе без синтетических вставок).
6. **Canonical HumanEval subset** (10 задач) и **LiveCodeBench Lite**.
