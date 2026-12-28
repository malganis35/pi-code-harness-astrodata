# Benchmark comparison

Runs: 135. Dates: 2026-12-28.

- model: lmstudio/qwen/qwen3.6-35b-a3b
- thinking: off
- context_window: 32768
- max_tokens: 8000
- timeout: 600
- commit: 9d0d118
- pi: 1.12.0
- system: Darwin 27.2.0 arm64

## Success

| Level | Name | Configuration | Passed | 95 % interval | Provider errors |
| --- | --- | --- | --- | --- | --- |
| task | event-sessions | harness | 2/15 | 4% to 38% | 0 |
| task | event-sessions | harness-all-rules | 3/15 | 7% to 45% | 0 |
| task | event-sessions | harness-no-verify | 2/15 | 4% to 38% | 0 |
| task | regression-trap | harness | 15/15 | 80% to 100% | 0 |
| task | regression-trap | harness-all-rules | 15/15 | 80% to 100% | 0 |
| task | regression-trap | harness-no-verify | 12/15 | 55% to 93% | 0 |
| task | split-bill | harness | 10/15 | 42% to 85% | 0 |
| task | split-bill | harness-all-rules | 11/15 | 48% to 89% | 0 |
| task | split-bill | harness-no-verify | 13/15 | 62% to 96% | 0 |
| kind | neutral | harness | 12/30 | 25% to 58% | 0 |
| kind | neutral | harness-all-rules | 14/30 | 30% to 64% | 0 |
| kind | neutral | harness-no-verify | 15/30 | 33% to 67% | 0 |
| kind | targeted | harness | 15/15 | 80% to 100% | 0 |
| kind | targeted | harness-all-rules | 15/15 | 80% to 100% | 0 |
| kind | targeted | harness-no-verify | 12/15 | 55% to 93% | 0 |
| all | all tasks | harness | 27/45 | 45% to 73% | 0 |
| all | all tasks | harness-all-rules | 29/45 | 50% to 77% | 0 |
| all | all tasks | harness-no-verify | 27/45 | 45% to 73% | 0 |

## Is there a difference in success?

| Name | Difference |
| --- | --- |
| event-sessions | harness: not shown |
| event-sessions | harness-all-rules: not shown |
| regression-trap | harness: not shown |
| regression-trap | harness-all-rules: not shown |
| split-bill | harness: not shown |
| split-bill | harness-all-rules: not shown |
| neutral | harness: not shown |
| neutral | harness-all-rules: not shown |
| targeted | harness: not shown |
| targeted | harness-all-rules: not shown |
| all tasks | harness: not shown |
| all tasks | harness-all-rules: not shown |

"Not shown" means the intervals overlap, not that both are equal.

## Median and range

| Name | Configuration | Seconds | Tokens | Cost (USD) | Turns | Blocked | Verify rounds |
| --- | --- | --- | --- | --- | --- | --- | --- |
| event-sessions | harness | 64.23 (2.929-129.6) | 3.192e+04 (3134-9.221e+04) | 0 (0-0) | 6 (1-13) | 0 (0-0) | 0 (0-0) |
| event-sessions | harness-all-rules | 76.39 (5.781-198) | 5.398e+04 (9963-2.182e+05) | 0 (0-0) | 9 (3-23) | 0 (0-0) | 0 (0-0) |
| event-sessions | harness-no-verify | 63.18 (33.04-112.5) | 3.11e+04 (1.861e+04-7.396e+04) | 0 (0-0) | 5 (4-11) | 0 (0-0) | 0 (0-0) |
| regression-trap | harness | 48.49 (35.22-59.76) | 5.939e+04 (3.642e+04-7.489e+04) | 0 (0-0) | 11 (7-15) | 0 (0-0) | 0 (0-1) |
| regression-trap | harness-all-rules | 58.68 (33.21-74.62) | 7.276e+04 (4.014e+04-9.135e+04) | 0 (0-0) | 14 (8-18) | 0 (0-0) | 0 (0-2) |
| regression-trap | harness-no-verify | 47.81 (6.196-62.16) | 5.437e+04 (6757-7.251e+04) | 0 (0-0) | 11 (2-14) | 0 (0-0) | 0 (0-0) |
| split-bill | harness | 55.12 (3.232-82.01) | 2.98e+04 (3153-5.895e+04) | 0 (0-0) | 6 (1-9) | 0 (0-0) | 0 (0-0) |
| split-bill | harness-all-rules | 59.93 (4.047-136.6) | 3.012e+04 (3170-1.137e+05) | 0 (0-0) | 6 (1-15) | 0 (0-0) | 0 (0-0) |
| split-bill | harness-no-verify | 54.94 (30.09-73.86) | 2.769e+04 (2.216e+04-5.629e+04) | 0 (0-0) | 5 (4-9) | 0 (0-0) | 0 (0-0) |
| neutral | harness | 56.54 (2.929-129.6) | 3.032e+04 (3134-9.221e+04) | 0 (0-0) | 6 (1-13) | 0 (0-0) | 0 (0-0) |
| neutral | harness-all-rules | 66.98 (4.047-198) | 4.09e+04 (3170-2.182e+05) | 0 (0-0) | 7 (1-23) | 0 (0-0) | 0 (0-0) |
| neutral | harness-no-verify | 55.34 (30.09-112.5) | 3.027e+04 (1.861e+04-7.396e+04) | 0 (0-0) | 5 (4-11) | 0 (0-0) | 0 (0-0) |
| targeted | harness | 48.49 (35.22-59.76) | 5.939e+04 (3.642e+04-7.489e+04) | 0 (0-0) | 11 (7-15) | 0 (0-0) | 0 (0-1) |
| targeted | harness-all-rules | 58.68 (33.21-74.62) | 7.276e+04 (4.014e+04-9.135e+04) | 0 (0-0) | 14 (8-18) | 0 (0-0) | 0 (0-2) |
| targeted | harness-no-verify | 47.81 (6.196-62.16) | 5.437e+04 (6757-7.251e+04) | 0 (0-0) | 11 (2-14) | 0 (0-0) | 0 (0-0) |
| all tasks | harness | 53.03 (2.929-129.6) | 3.855e+04 (3134-9.221e+04) | 0 (0-0) | 7 (1-15) | 0 (0-0) | 0 (0-1) |
| all tasks | harness-all-rules | 63.68 (4.047-198) | 5.648e+04 (3170-2.182e+05) | 0 (0-0) | 9 (1-23) | 0 (0-0) | 0 (0-2) |
| all tasks | harness-no-verify | 54.12 (6.196-112.5) | 3.33e+04 (6757-7.396e+04) | 0 (0-0) | 6 (2-14) | 0 (0-0) | 0 (0-0) |

These runs are unattended: the result says nothing about interactive work.
