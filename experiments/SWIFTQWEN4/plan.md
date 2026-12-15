# SWIFTQWEN4: Swift-Qwen4-35B-A3B против базового Qwen4-35B-A3B на RTX 4060 Ti

Статус: running (создан 2026-12-13). Вопрос: даёт ли дообученный `ukisai/Swift-Qwen4-35B-A3B`
(сокращённые reasoning-трассы) выигрыш по времени до корректного завершённого ответа при том же
контексте и качестве, и какая конфигурация Strata даёт лучший баланс «контекст — decode — качество»
на 16 ГиБ VRAM.

## Гипотезы

1. На одинаковом кванте (GSQ-RCO IQ3_XXS) и одинаковой сборке Strata Swift выдаёт меньше
   reasoning-токенов и завершает задачи быстрее, не ухудшая короткое качество и retrieval.
2. `xhigh` для Swift лучше, чем `low/high`: авторы обучали и мерили модель на `xhigh`.
3. IQ3_XXS (все эксперты ≈11.3 ГиБ) на 4060 Ti быстрее IQ4_XS из-за отсутствия промахов
   экспертного кеша; скорость длинного decode сопоставима с прежними 73–76 ток/с @250K.
4. Актуальный движок 0.1.79 (v0.2.30) даёт измеримый выигрыш относительно проверенного
   `3c7556d`, в том числе за счёт GSQ-RCO-ядер и исправлений Qwen4 (EOS/thinking).

## Артефакты

| Роль | Источник | Файлы |
|---|---|---|
| Swift shard 1 | `ukisai/Swift-Qwen4-35B-A3B-GSQ-RCO-GGUF` | `Swift-...-IQ3_XXS-00001-of-00002.gguf` (14.47 GiB) |
| База shard 1 | `ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF` | `Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf` (14.47 GiB) |
| PLE / n-gram | уже есть локально в UD-IQ4_XS | `Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf` (10.73 GiB, IQ4_NL); таблица n-gram не меняется дообучением Swift |
| Vision | ISTA | `mmproj-Qwen4-35B-A3B-BF16.gguf` (0.84 GiB) |
| MTP | внутри shard 1, `blk.40` Q4_K | извлекается `qwen4_mtp_rt.py` |

Оба shard 1 проверяются по `SHA256SUMS.txt` до конвертации. Диск: raw-файлы — `F:\_AI\models\Qwen4-35B-A3B-GSQ-RCO`,
PLE — существующий shard 2 от UD-IQ4_XS. Скачивание последовательное: сначала Swift (тесты идут,
пока качается база), затем ISTA. Канал стенда ограничен ~1.6 МБ/с на весь HF, поэтому 15.5 ГБ =
около 2.7 ч на файл.

## Runtime

- Проверенный sm89-форк alesha-pro `3c7556d` (движок `build-sm89-cu128/Release/strata.exe`,
  CUDA 12.8, sm_89; SHA-256 фиксируется в manifest). Официальный релиз 0.2.30 / q4-lite 0.1.79
  скачать не удалось: канал стенда ~1.6 МБ/с, релиз снят с очереди, чтобы не задерживать модели.
- Подготовка: `iq_pack.py --compat-bf16` из shard 1 (native GSQ-RCO эксперты остаются в GGUF) и
  `qwen4_mtp_rt.py --experts q4_0`; uniform expert profile 40×256 из профиля IQ4.
- Один слот, `--kv int8`, `--vram-reserve-mib 1200`, `--ple-io ram`, `--expert-cache auto`,
  `--resident-budget-gib 12`, `--spec 2..4` (`--mtp-q4 all`).
- Запуск на изолированном порту :18110 через `terminal/serve/server.py`; production-шлюз
  llama-swap останавливается только на время прогона и восстанавливается после.

## Гейты

1. **Intake/SHA** — оба файла и PLE совпали с SHA256SUMS; runtime exe SHA-256 сверен с релизом.
2. **Compatibility smoke** — загрузка, 32K, greedy, `[DONE]`, корректный ответ; иначе стоп.
3. **Контекст** — 64K → 128K → 256K; retrieval на реальных токенах; 256K считается подтверждённым
   только после полного ответа по документу ~247–250K.
4. **Скорость** — matched A/B: одинаковые prompt, sampling, лимиты, MTP, KV и слот; минимум 3
   повтора; отдельно cold load, TTFT, prefill, decode на коротком и длинном контексте.
5. **Качество** — короткий smoke (арифметика/JSON/tool/русский), retrieval, xhigh/low; полный
   агентный benchmark — только если остаётся время и предыдущие гейты пройдены.
6. **Stability** — ошибки/OOM/timeout и пики VRAM/RAM фиксируются; любой fail не замалчивается.

Критерий выбора: максимальный подтверждённый полезный контекст → decode/TTFT на целевой нагрузке
(порог ≥10% по медиане) → качество. `finish_reason=length` годится для throughput, но не как
завершённая задача.

## Матрица

| # | Модель | Контекст | MTP | Вход | Цель |
|---|---|---|---|---|---|
| 1 | ISTA / Swift | 32K | 2 | 2K | smoke, формат |
| 2 | ISTA / Swift | 64K/128K/256K | 2 | ≤48K | влияние окна на скорость |
| 3 | ISTA / Swift | 128K | off/2/4 | 32K | MTP A/B |
| 4 | ISTA / Swift | 128K | лучший | 126K | retrieval |
| 5 | ISTA / Swift | 256K | лучший | ~247K | реальный корпус + retrieval |
| 6 | ISTA / Swift | 128K | лучший | 32K | quality smoke, effort low/xhigh |
| 7 | Swift | 128K | лучший | sample | vision, tool, JSON schema |

## Evidence

`D:/AI/evidence/benchmark-models/SWIFTQWEN4/<run-id>/`: manifest.json, команды, логи engine/server,
request/response JSON, timings, nvidia-smi сэмплы, summary.json и решение.

## Ограничения

- Контекст и скорость одного прогона не доказывают устойчивость на произвольных 250K документах.
- Внешние бенчмарки авторов (Terminal-Bench/LiveCodeBench) не переносятся на локальный квант.
- Сравнение Swift vs ISTA изолирует дообучение; сравнение с IQ4_XS — конфигурации целиком.
