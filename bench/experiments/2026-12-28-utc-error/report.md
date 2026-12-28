# Benchmark comparison

Runs: 10. Dates: 2026-12-28.

- model: lmstudio/qwen/qwen3.6-35b-a3b
- thinking: off
- context_window: 32768
- max_tokens: 8000
- timeout: 600
- commit: e6b141a
- pi: 1.12.0
- system: Darwin 27.2.0 arm64

## Success

| Level | Name | Configuration | Passed | 95 % interval | Provider errors |
| --- | --- | --- | --- | --- | --- |
| task | event-sessions | harness | 3/10 | 11% to 60% | 0 |
| kind | neutral | harness | 3/10 | 11% to 60% | 0 |
| all | all tasks | harness | 3/10 | 11% to 60% | 0 |

## Median and range

| Name | Configuration | Seconds | Tokens | Cost (USD) | Turns | Blocked | Verify rounds |
| --- | --- | --- | --- | --- | --- | --- | --- |
| event-sessions | harness | 92.96 (50.74-166.7) | 1.068e+05 (4.366e+04-3.54e+05) | 0 (0-0) | 13.5 (7-35) | 0 (0-0) | 0 (0-3) |
| neutral | harness | 92.96 (50.74-166.7) | 1.068e+05 (4.366e+04-3.54e+05) | 0 (0-0) | 13.5 (7-35) | 0 (0-0) | 0 (0-3) |
| all tasks | harness | 92.96 (50.74-166.7) | 1.068e+05 (4.366e+04-3.54e+05) | 0 (0-0) | 13.5 (7-35) | 0 (0-0) | 0 (0-3) |

These runs are unattended: the result says nothing about interactive work.
