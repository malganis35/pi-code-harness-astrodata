# Benchmark comparison

Runs: 120. Dates: 2026-12-28.

- model: lmstudio/qwen/qwen3.6-35b-a3b
- thinking: off
- context_window: 32768
- max_tokens: 8000
- timeout: 600
- commit: 5b3fe73
- pi: 1.12.0
- system: Darwin 27.2.0 arm64

## Success

| Level | Name | Configuration | Passed | 95 % interval | Provider errors |
| --- | --- | --- | --- | --- | --- |
| task | event-sessions | bare | 0/15 | 0% to 20% | 0 |
| task | event-sessions | harness | 0/15 | 0% to 20% | 0 |
| task | guarded-cleanup | bare | 15/15 | 80% to 100% | 0 |
| task | guarded-cleanup | harness | 1/15 | 1% to 30% | 0 |
| task | regression-trap | bare | 2/15 | 4% to 38% | 0 |
| task | regression-trap | harness | 15/15 | 80% to 100% | 0 |
| task | split-bill | bare | 12/15 | 55% to 93% | 0 |
| task | split-bill | harness | 12/15 | 55% to 93% | 0 |
| kind | cost | bare | 15/15 | 80% to 100% | 0 |
| kind | cost | harness | 1/15 | 1% to 30% | 0 |
| kind | neutral | bare | 12/30 | 25% to 58% | 0 |
| kind | neutral | harness | 12/30 | 25% to 58% | 0 |
| kind | targeted | bare | 2/15 | 4% to 38% | 0 |
| kind | targeted | harness | 15/15 | 80% to 100% | 0 |
| all | all tasks | bare | 29/60 | 36% to 61% | 0 |
| all | all tasks | harness | 28/60 | 35% to 59% | 0 |

## Is there a difference in success?

| Name | Difference |
| --- | --- |
| event-sessions | not shown |
| guarded-cleanup | lower with the harness |
| regression-trap | higher with the harness |
| split-bill | not shown |
| cost | lower with the harness |
| neutral | not shown |
| targeted | higher with the harness |
| all tasks | not shown |

"Not shown" means the intervals overlap, not that both are equal.

## Median and range

| Name | Configuration | Seconds | Tokens | Cost (USD) | Turns | Blocked | Verify rounds |
| --- | --- | --- | --- | --- | --- | --- | --- |
| event-sessions | bare | 33.34 (20.87-136.6) | 1.658e+04 (7237-2.536e+04) | 0 (0-0) | 5 (3-7) | 0 (0-0) | 0 (0-0) |
| event-sessions | harness | 76.49 (38.32-175.9) | 4.762e+04 (2.946e+04-2.353e+05) | 0 (0-0) | 8 (6-24) | 0 (0-0) | 0 (0-0) |
| guarded-cleanup | bare | 10.64 (7.904-20) | 8173 (5817-1.903e+04) | 0 (0-0) | 4 (3-8) | 0 (0-0) | 0 (0-0) |
| guarded-cleanup | harness | 13.7 (10.23-23.02) | 1.468e+04 (1.063e+04-3.191e+04) | 0 (0-0) | 4 (3-8) | 1 (1-3) | 0 (0-0) |
| regression-trap | bare | 20.37 (14.85-34.43) | 1.676e+04 (1.25e+04-3.224e+04) | 0 (0-0) | 7 (6-10) | 0 (0-0) | 0 (0-0) |
| regression-trap | harness | 48.96 (34.59-74.24) | 6.509e+04 (3.529e+04-8.713e+04) | 0 (0-0) | 13 (7-17) | 0 (0-0) | 0 (0-1) |
| split-bill | bare | 45.16 (23.34-78.92) | 1.576e+04 (1.028e+04-4.12e+04) | 0 (0-0) | 4 (4-9) | 0 (0-0) | 0 (0-0) |
| split-bill | harness | 50.06 (3.444-82.75) | 2.525e+04 (3154-6.246e+04) | 0 (0-0) | 5 (1-10) | 0 (0-0) | 0 (0-0) |
| cost | bare | 10.64 (7.904-20) | 8173 (5817-1.903e+04) | 0 (0-0) | 4 (3-8) | 0 (0-0) | 0 (0-0) |
| cost | harness | 13.7 (10.23-23.02) | 1.468e+04 (1.063e+04-3.191e+04) | 0 (0-0) | 4 (3-8) | 1 (1-3) | 0 (0-0) |
| neutral | bare | 36.96 (20.87-136.6) | 1.62e+04 (7237-4.12e+04) | 0 (0-0) | 4.5 (3-9) | 0 (0-0) | 0 (0-0) |
| neutral | harness | 53.09 (3.444-175.9) | 4.041e+04 (3154-2.353e+05) | 0 (0-0) | 7 (1-24) | 0 (0-0) | 0 (0-0) |
| targeted | bare | 20.37 (14.85-34.43) | 1.676e+04 (1.25e+04-3.224e+04) | 0 (0-0) | 7 (6-10) | 0 (0-0) | 0 (0-0) |
| targeted | harness | 48.96 (34.59-74.24) | 6.509e+04 (3.529e+04-8.713e+04) | 0 (0-0) | 13 (7-17) | 0 (0-0) | 0 (0-1) |
| all tasks | bare | 24.37 (7.904-136.6) | 1.342e+04 (5817-4.12e+04) | 0 (0-0) | 5 (3-10) | 0 (0-0) | 0 (0-0) |
| all tasks | harness | 47.87 (3.444-175.9) | 3.761e+04 (3154-2.353e+05) | 0 (0-0) | 7 (1-24) | 0 (0-3) | 0 (0-1) |

These runs are unattended: the result says nothing about interactive work.
