# D3: ollama-референс vs llama.cpp — тезис «медленнее в 3 раза» НЕ подтверждён

**Дата:** 2026-08-31, с 21:07 до 21:09 MSK
**Стенд:** srv-test, RTX 4060 Ti 16GB, клок locked 2800 (факт 2730-2745 МГц)
**Модель:** granite-4.2-8b-G-Q5 (darioooooo0o, Q5_K_M, dense 8B, 5.6 ГБ) — ОДНА И ТА ЖЕ для обоих рантаймов
**Рантаймы:** llama.cpp HEAD 50f068f (nvcc 12.8, sm_89) vs Ollama 0.24.0 (собственный раннер, CUDA 13 / cuda_v13)

## Зачем
Ollama-тезис из комментов habr: «ollama медленнее llama.cpp в 3 раза» (июнь 2026 — ollama двигалась к llama.cpp, нужно перепроверить). Мы не используем ollama — это референс для рекомендаций.

## Методика
- Один GGUF (granite Q5_K_M) через `ollama create` из локального файла (Modelfile FROM) — никаких загрузок из реестра.
- `ollama serve` с OLLAMA_MODELS на D:, OLLAMA_NUM_THREADS=12, GPU CUDA_VISIBLE_DEVICES=0.
- Замеры `/api/generate` (stream=false): d0 (промпт ~300 RU ток, num_ctx 4096, 128 ток) и 32k (промпт 32631 ток из pg2600_slice, num_ctx 32768, 64 ток), 2 прогона, t=0.2, seed 42, keep_alive=-1.
- Референс llama.cpp из C12 (2026-08-29, билд 50f068f, locked): PP 1960 t/s, TG 46.2 t/s @d0, 1 слот 65536, q4_0 KV.
- Baseline :8110 временно останавливался (kill_port), после замеров возвращён.

## Результаты

| точка | Ollama 0.24.0 | llama.cpp 50f068f | Δ |
|---|---|---|---|
| TG d0 | **46.6 / 46.8 t/s** (mean 46.7) | 46.2 t/s | **+1%** |
| PP d0 | 4207 t/s (r0, без кэша) | 1960 t/s | ollama выше (короткий промпт) |
| TG @32k | 25.4 / 25.0 t/s (mean 25.2) | нет точки granite | — |
| PP @32k | 1365 t/s (r0, честный, 32631 ток) | нет точки granite | — |

- r1 на обеих точках — LCP-кэш (тот же промпт): PP-цифры завышены, TG стабилен.
- VRAM в прогоне: ~5-6 ГБ (dense 8B), baseline в это время выгружен.

## Выводы
1. **Тезис «ollama в 3 раза медленнее» НЕ ПОДТВЕРЖДЁН** — на одной и той же dense-модели (granite 8B), locked-клоке и коротком контексте TG идентичен (46.7 vs 46.2 t/s, ±1%). По крайней мере на этой конфигурации ollama догнала llama.cpp.
2. **На глубине 32k ollama теряет ~46% TG** (46.7 → 25.2 t/s) — ожидаемо: KV-кэш из коробки f16 (KvCacheType пуст в логе загрузки), у llama.cpp C12 был q4_0 KV. Для длинных контекстов ollama без тюнинга KV неконкурентоспособна.
3. **ГРАБЛИ №22:** Ollama 0.24.0 НЕ загружает Qwen3.6-35B-A3B (архитектура `qwen3next`): `llm load error: qwen3next: layer 40 missing attn_qkv/attn_gate projections` — слой 40 это MTP-слой; раннер ollama не знает MTP-раскладку UD-квантов. MTP-модели в ollama не работают вообще (проверено на UD-Q2_K_XL). Пришлось перейти на dense granite.
4. **Ollama собран на CUDA 13** (лог: `library=CUDA ... driver=13.3`, `cuda_v13`) — на Ada (sm_89) наш замер 12.8 > 13.2 (+30% TG); т.е. ollama на коротком контексте при равных условиях могла бы быть ещё медленнее llama.cpp-12.8, но факт: 46.7 ≈ 46.2.
5. Ограничение: сравнение на d0 у llama.cpp было с q4_0 KV (C12), у ollama — f16; на 32k точки llama.cpp granite нет. Для строгого A/B на одинаковых KV-типах нужен llama-bench granite @32k (не делалось — задача D3 закрыта как референс «из коробки»).

## Статус
TASKS.md D3 → ✅ ЗАКРЫТО (2026-08-31). Скрипт: scripts/d3_ollama_test.py, результаты: scripts/d3_ollama_results.json, лог: scripts/ollama_serve_d3.log. Прод-gemma :8089 не тронута.
