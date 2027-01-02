@alesha-pro Following up on [your review](https://github.com/alesha-pro/Tundra/pull/6#issuecomment-8281637891): **5/5 facts with W8A8 both on and off in every run**. All eight responses were identical strict JSON and finished with `stop`. Disabling W8A8 increased response time by 7.09%, so I'm closing this PR and recommending that Ada keep its current default.

| Median | Default (W8A8 active) | `STRATA_PF_GEMM_W8A8=0` |
|---|---:|---:|
| Request time ± MAD, excluding load and warmup | 38.583 ± 0.029 s | 41.319 ± 0.016 s |
| Prefill | 3460.15 tok/s | 3231.35 tok/s |
| Recall | 5/5 × 4 | 5/5 × 4 |

Two ABBA blocks, fresh processes, one checked warmup each. Swift Qwen4-35B-A3B, 131,063 prompt tokens (0 cached) + 64 output, greedy seed 42, MTP window 12, 8,400 expert slots, INT8 KV with 16,384 resident cells. The W8A8 Tensor Core log marker appeared only in A. Same binary for both arms: `2c2b251d6` with the wide-build LoRA scope fix later included in `03983ee11`. Physical RTX 4060 Ti 16 GB, Windows 11, CUDA 12.8.93, driver 610.88, unlocked clocks.

This repeats one five-fact prompt, not eight independent datasets. It gives no evidence of a recall loss on this Ada workload and says nothing about changing the sm_86 default. Thanks for asking for the isolated comparison.
