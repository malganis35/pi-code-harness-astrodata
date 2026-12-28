# Benchmark comparison

Runs: 20. Dates: 2026-12-28.

- model: lmstudio/qwen/qwen3.6-35b-a3b
- thinking: off
- context_window: 32768
- max_tokens: 8000
- timeout: 600
- commit: 34c5ece
- pi: 1.12.0
- system: Darwin 27.2.0 arm64

## Success

| Level | Name | Configuration | Passed | 95 % interval | Provider errors |
| --- | --- | --- | --- | --- | --- |
| task | guarded-cleanup | bare | 5/5 | 57% to 100% | 0 |
| task | multi-file-pipeline | bare | 5/5 | 57% to 100% | 0 |
| task | regression-trap | bare | 2/5 | 12% to 77% | 0 |
| task | typed-feature | bare | 5/5 | 57% to 100% | 0 |
| kind | cost | bare | 5/5 | 57% to 100% | 0 |
| kind | neutral | bare | 5/5 | 57% to 100% | 0 |
| kind | targeted | bare | 7/10 | 40% to 89% | 0 |
| all | all tasks | bare | 17/20 | 64% to 95% | 0 |

## Median and range

| Name | Configuration | Seconds | Tokens | Cost (USD) | Turns | Blocked | Verify rounds |
| --- | --- | --- | --- | --- | --- | --- | --- |
| guarded-cleanup | bare | 9.026 (8.585-12.04) | 8390 (8152-1.085e+04) | 0 (0-0) | 4 (4-5) | 0 (0-0) | 0 (0-0) |
| multi-file-pipeline | bare | 31.39 (24.5-46.64) | 2.272e+04 (1.684e+04-4.581e+04) | 0 (0-0) | 7 (6-11) | 0 (0-0) | 0 (0-0) |
| regression-trap | bare | 19.49 (14.44-28.13) | 2.115e+04 (1.32e+04-3.944e+04) | 0 (0-0) | 9 (6-13) | 0 (0-0) | 0 (0-0) |
| typed-feature | bare | 8.788 (8.234-10.97) | 8153 (8000-1.074e+04) | 0 (0-0) | 4 (4-5) | 0 (0-0) | 0 (0-0) |
| cost | bare | 9.026 (8.585-12.04) | 8390 (8152-1.085e+04) | 0 (0-0) | 4 (4-5) | 0 (0-0) | 0 (0-0) |
| neutral | bare | 31.39 (24.5-46.64) | 2.272e+04 (1.684e+04-4.581e+04) | 0 (0-0) | 7 (6-11) | 0 (0-0) | 0 (0-0) |
| targeted | bare | 12.71 (8.234-28.13) | 1.197e+04 (8000-3.944e+04) | 0 (0-0) | 5.5 (4-13) | 0 (0-0) | 0 (0-0) |
| all tasks | bare | 13.24 (8.234-46.64) | 1.202e+04 (8000-4.581e+04) | 0 (0-0) | 5.5 (4-13) | 0 (0-0) | 0 (0-0) |

These runs are unattended: the result says nothing about interactive work.
