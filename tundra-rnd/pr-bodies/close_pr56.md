Closing this PR after isolated same-day A-B-B-A verification on RTX 4060 Ti 16 GB (`sm_89`, `Swift-Qwen4-35B-A3B` IQ3_XXS, MTP4, 256K context, base `0ffceb1fd`):

- `code-edit`: PP `-0.13%` (`3162.8 -> 3158.8 tok/s`), TG `+0.20%` (`326.4 -> 327.05 tok/s`), exact parity (`ec58f3a65e2f4c70`), `2x stop`.
- `diff-edit`: PP `-0.21%` (`3226.25 -> 3219.4 tok/s`), TG **`-1.92%`** (`184.55 -> 181.0 tok/s`).
- `json-write`: baseline completed `2x stop` (`6294` tokens, `273.5 tok/s`), whereas `STRATA_ADAPT_FETCH=2` hit **`finish_reason=length`** on run 2 (`12288` tokens) with output divergence.

Keeping `STRATA_ADAPT_FETCH=2` opt-in on 16 GiB `sm_89` avoids the `diff-edit` regression and the repetition/length failure. I will keep the `json-write` `STRATA_ADAPT_FETCH=2` trigger in mind as a diagnostic lead for #29.
