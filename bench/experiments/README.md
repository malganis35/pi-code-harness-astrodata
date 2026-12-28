# Experiments

Written by `scripts/experiment.py index`: do not edit. See
[the benchmark](../../docs/benchmark.md#experiments).

| Experiment | Model | Passed | Question | Conclusion |
| --- | --- | --- | --- | --- |
| [2026-12-28-with-and-without-harness](2026-12-28-with-and-without-harness/record.md) | lmstudio/qwen/qwen3.6-35b-a3b | bare 29/60, harness 28/60 | Does the harness help a local model on four small unattended tasks? | Overall success is about equal: better on one targeted task, worse where `guard` blocks a deletion, about twice the time. |
| [2026-12-28-verify-ablation](2026-12-28-verify-ablation/record.md) | lmstudio/qwen/qwen3.6-35b-a3b | harness 27/45, harness-all-rules 29/45, harness-no-verify 27/45 | Does verify help, and does limiting it to errors change anything? | No variant of `verify` succeeds more often than no `verify` at all, so by the rule above the hint after an edit should go. The end checks show a small, real mechanism that these numbers are too few to prove. |
| [2026-12-28-utc-error](2026-12-28-utc-error/record.md) | lmstudio/qwen/qwen3.6-35b-a3b | harness 3/10 | Where does the datetime UTC error of event-sessions with the harness come from? | The error comes from the harness: `verify` relays a `ruff` hint after each edit, and the model applies it wrongly. |
| [2026-12-28-pilot-2](2026-12-28-pilot-2/record.md) | lmstudio/qwen/qwen3.6-35b-a3b | bare 8/15 | Do the three harder candidate tasks separate good from bad attempts? | `split-bill` and `event-sessions` separate runs and are kept. |
| [2026-12-28-pilot-1](2026-12-28-pilot-1/record.md) | lmstudio/qwen/qwen3.6-35b-a3b | bare 17/20 | Do the first four tasks sometimes pass and sometimes fail with Pi alone? | One task separates runs, two are too easy, one behaves as intended. |
