# Experiments

Written by `scripts/experiment.py index`: do not edit. See
[the benchmark](../../docs/benchmark.md#experiments).

| Experiment | Model | Passed | Question | Conclusion |
| --- | --- | --- | --- | --- |
| [2026-12-28-with-and-without-harness](2026-12-28-with-and-without-harness/record.md) | lmstudio/qwen/qwen3.6-35b-a3b | bare 29/60, harness 28/60 | Does the harness help a local model on four small unattended tasks? | Overall success is about equal: better on one targeted task, worse where `guard` blocks a deletion, about twice the time. |
| [2026-12-28-pilot-2](2026-12-28-pilot-2/record.md) | lmstudio/qwen/qwen3.6-35b-a3b | bare 8/15 | Do the three harder candidate tasks separate good from bad attempts? | `split-bill` and `event-sessions` separate runs and are kept. |
| [2026-12-28-pilot-1](2026-12-28-pilot-1/record.md) | lmstudio/qwen/qwen3.6-35b-a3b | bare 17/20 | Do the first four tasks sometimes pass and sometimes fail with Pi alone? | One task separates runs, two are too easy, one behaves as intended. |
