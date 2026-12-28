# Benchmark comparison

Runs: 15. Dates: 2026-12-28.

- model: lmstudio/qwen/qwen3.6-35b-a3b
- thinking: off
- context_window: 32768
- max_tokens: 8000
- timeout: 600
- commit: 78386ee
- pi: 1.12.0
- system: Darwin 27.2.0 arm64

## Success

| Level | Name | Configuration | Passed | 95 % interval | Provider errors |
| --- | --- | --- | --- | --- | --- |
| task | event-sessions | bare | 1/5 | 4% to 62% | 0 |
| task | layered-config | bare | 4/5 | 38% to 96% | 0 |
| task | split-bill | bare | 3/5 | 23% to 88% | 0 |
| kind | neutral | bare | 8/15 | 30% to 75% | 0 |
| all | all tasks | bare | 8/15 | 30% to 75% | 0 |

## Median and range

| Name | Configuration | Seconds | Tokens | Cost (USD) | Turns | Blocked | Verify rounds |
| --- | --- | --- | --- | --- | --- | --- | --- |
| event-sessions | bare | 47.17 (40.02-64.01) | 2.574e+04 (2.026e+04-5.164e+04) | 0 (0-0) | 7 (5-10) | 0 (0-0) | 0 (0-0) |
| layered-config | bare | 39.84 (23.67-129.9) | 1.822e+04 (1.261e+04-8.797e+04) | 0 (0-0) | 5 (4-11) | 0 (0-0) | 0 (0-0) |
| split-bill | bare | 31.94 (13.79-47.93) | 1.361e+04 (6786-3.741e+04) | 0 (0-0) | 4 (3-9) | 0 (0-0) | 0 (0-0) |
| neutral | bare | 40.89 (13.79-129.9) | 2.52e+04 (6786-8.797e+04) | 0 (0-0) | 6 (3-11) | 0 (0-0) | 0 (0-0) |
| all tasks | bare | 40.89 (13.79-129.9) | 2.52e+04 (6786-8.797e+04) | 0 (0-0) | 6 (3-11) | 0 (0-0) | 0 (0-0) |

These runs are unattended: the result says nothing about interactive work.
