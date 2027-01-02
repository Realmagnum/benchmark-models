I isolated the memory effect on **unmodified upstream** `c30b4d86b`. On the same RTX 4060 Ti 16 GB, setting `CUDA_MODULE_LOADING=LAZY` instead of `EAGER` before launch reproduced the memory savings without the host prototype. Same executable, 3,212 fixed expert slots, INT8 KV with 16,384 resident cells, two ABBA blocks per model, clocks unlocked.

| Workload | Median sampled peak VRAM (MiB) | Short sequence wall time change | Noise threshold |
|---|---:|---:|---:|
| Swift MTP4 | 8,440 → 8,118 | +1.82% | 2.23% |
| FROST3.5 DFlash2, window 8, no MTP | 10,126 → 9,800 | −0.31% | 2.00% |

The 49+292 sequence matched in all eight runs per model. The Swift suite also included a separate strict one-line code task: 3/4 passed per arm; one answer per arm added Markdown, so that suite failed the overall quality gate. FROST accepted 254/259 draft tokens in every run. Peaks are sampled every two seconds.

**128K follow-up:** the short-run peak savings did not carry over to FROST3.5 long prefill. With the same settings, two ABBA blocks, 131,063 uncached input tokens and 64 output tokens, the engine reported 5,889 → 6,215 MiB free before prefill. Median sampled peak usage was **12,884 MiB in both arms**. Median wall time was 43.355 → 43.393 s (+0.09%, 2% threshold). All eight strict JSON answers matched, with 5/5 facts each.

I recommend keeping this an operator choice via the existing CUDA variable. These runs show no reliable speedup and do not test the original PR's kernel changes or physical Ampere hardware. AI-assisted analysis.
