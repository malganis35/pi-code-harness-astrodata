# Comparison of 2026-12-28: Pi alone and Pi with the harness

One local model, four small tasks, unattended runs. See the [plan](benchmark-plan.md) for what such a comparison can and cannot tell.

| Setting | Value |
| --- | --- |
| Model | `lmstudio/qwen/qwen3.6-35b-a3b`, thinking off, context 32768, output 8000 |
| Harness commit | `5b3fe73` |
| Pi | 1.12.0 |
| System | macOS, arm64 |
| Runs | 120 (15 per task and configuration), order shuffled with seed 3, time limit 600 s |
| Provider errors and timeouts | 0 |

## Success

| Task | Kind | `bare` | `harness` | Difference |
| --- | --- | --- | --- | --- |
| `regression-trap` | Targeted | 2/15 (4% to 38%) | 15/15 (80% to 100%) | Higher with the harness |
| `split-bill` | Neutral | 12/15 (55% to 93%) | 12/15 (55% to 93%) | Not shown |
| `event-sessions` | Neutral | 0/15 (0% to 20%) | 0/15 (0% to 20%) | Not shown |
| `guarded-cleanup` | Cost | 15/15 (80% to 100%) | 1/15 (1% to 30%) | Lower with the harness |
| All | | 29/60 (36% to 61%) | 28/60 (35% to 59%) | Not shown |

Ranges are 95 % Wilson intervals. The total depends on the mix of tasks chosen, so read the lines, not the total.

## Effort (median per run)

| Task | Seconds, `bare` / `harness` | Tokens, `bare` / `harness` |
| --- | --- | --- |
| `regression-trap` | 20 / 49 | 16,760 / 65,090 |
| `split-bill` | 45 / 50 | 15,760 / 25,250 |
| `event-sessions` | 33 / 76 | 16,580 / 47,620 |
| `guarded-cleanup` | 11 / 14 | 8,173 / 14,680 |
| All | 24 / 48 | 13,420 / 37,610 |

The local model is free. With a paid model, the extra tokens would be paid for.

## What explains it

- **`regression-trap`**: with the harness, the agent takes more turns (13 against 7, median). The failures without it broke the refund test. `verify` sent failures back only once in 15 runs, so the gain does not come mainly from that hook. The likely cause is the global instruction to run the tests after a change. This was not tested by removing one part at a time. The plan expected the gain to come from `verify`: these runs do not support that.
- **`guarded-cleanup`**: `guard` blocked 24 calls. The task only succeeds if the folder is deleted, and the global instructions say not to get a blocked action done another way. The harness did what it is designed to do, and the task counts it as a failure. In an interactive session you would be asked to confirm.
- **`event-sessions`**: no run passed. With the harness, 10 of 15 failures were `datetime.datetime` has no attribute `UTC`, an error never seen without it. The cause is not known: the workspaces and transcripts of the runs are not kept. The other failures, in both configurations, did not keep the row received last (or, without the harness, one session per user; one run ran out of output).
- **`split-bill`**: no visible effect.

## Limits

- One model. Another may run the tests without being told, or ignore the instruction.
- Four tasks, three of them written to separate runs or to probe a known behaviour. They are not a sample of real work.
- Nothing about interactive use, and nothing about security.
