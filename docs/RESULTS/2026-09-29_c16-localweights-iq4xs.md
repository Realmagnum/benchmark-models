# C16 — localweights IQ4_XS + Q8nextn

## Паспорт прогона

- **Модель:** `localweights/Qwen3.6-35B-A3B-MTP-IQ4_XS-Q8nextn-GGUF`, MoE Qwen3.6-35B-A3B; основной IQ4_XS-квант с встроенной Q8_0 nextn/MTP-головой, файл 19.4 GB.
- **Цель:** определить, даёт ли native MTP заметный выигрыш, проверить совместимость DFlash и выяснить, освобождает ли меньший квант VRAM для устойчивого контекста на 16-GB GPU.
- **Стенд:** RTX 4060 Ti 16 GB; mainline llama.cpp `50f068f`, CUDA 12.8, GPU locked 2800 MHz.
- **Общие параметры:** `--fit on --fit-ctx <ctx> -c <ctx> -ctk q4_0 -ctv q4_0 -fa on -t 12 -b 2048 -ub 512 -np 1`; native MTP — `draft-mtp n=2..5`, DFlash — `williamliao` Q8_0, `draft-dflash n=4`.

## 64k speed matrix

| Mode | TG t/s | VRAM |
|---|---:|---:|
| baseline | 60.83 | 14729 MiB |
| native MTP n2 | 70.33 | 14725 MiB |
| **native MTP n3** | **73.28** | 14667 MiB |
| native MTP n4 | 68.02 | 14583 MiB |
| native MTP n5 | 62.58 | 14505 MiB |
| DFlash n4 | 50.29 | 15963 MiB |

Native MTP n3 is the speed winner and exceeds the 50 t/s C16 threshold. DFlash is compatible on this runtime but is slower for this target.

## Real-context retrieval

User-supplied `corpus/books/Лабиринт отражений.txt` replaced the stale historical `corpus/labirint.txt` (a 404 page). Every injected needle was retrieved exactly.

| Actual prompt tokens | MTP n3 | DFlash n4 |
|---:|:---:|:---:|
| 65,526 | PASS | PASS |
| 131,827 | PASS | PASS |
| 197,903 | PASS | PASS |
| 246,622 | PASS | PASS |

The NIAH ≥196k criterion is met by both modes. Peak observed VRAM was 16,018 MiB (DFlash at 65k); at 246k it was 15,028 MiB (MTP) and 15,894 MiB (DFlash).

## LiveCodeBench Lite

DFlash n4: **43/50 (86%)**, above the 50% criterion.

Artifacts: `scripts/c16_speed_matrix_50f068f.json`, `scripts/c16_context_ladder_labirint.json`, `scripts/c16_livecodebench_dflash_n4.jsonl`, and their isolated server logs.
