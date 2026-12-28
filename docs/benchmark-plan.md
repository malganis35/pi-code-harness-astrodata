# Plan: does the harness help?

**Status: all seven steps are done (2026-12-28). [Results of the comparison](../bench/experiments/2026-12-28-with-and-without-harness/record.md).**

The [current benchmark](benchmark.md) compares models. This plan extends it to compare Pi alone with Pi plus the harness, on the same model and the same tasks.

## What it can and cannot tell

Runs are unattended (`pi --mode json -p`), so only part of the harness acts:

| Part | In an unattended run |
| --- | --- |
| `verify`, edit hooks, skills | Act |
| `guard` | Blocks what it would ask you to confirm |
| `before_settle` hooks | Not run: they need your agreement |
| Commands (`/review`, `/diff`, `/btw`, `/teach`...), rewind, plan mode | Never used |

A result applies to unattended runs with one model and these tasks. It says nothing about interactive work. Security is out of scope: a model may refuse on its own, so the `guard` tests stay the evidence.

## Configurations

| Name | Content |
| --- | --- |
| `bare` | A temporary agent folder with `models.json` only |
| `harness` | The same, plus a copy of this package, the three packages the bootstrap installs and the global instructions. No MCP server |

- Each run gets a fresh temporary `HOME`, `PI_CODING_AGENT_DIR` and project. Your configuration is never read or written.
- The package copy holds only `extensions/`, `prompts/`, `skills/` and `package.json`, so the agent cannot reach the task solutions through it.
- Both get the same model, `--thinking` level, context and output limits, time limit and project trust flag. Temperature is left to the provider and recorded as such.
- The `uv` cache is shared and filled before the first run, so downloads are not timed.
- The order of runs is shuffled, with a recorded seed.

## Tasks

New tasks go in `bench/compare-tasks`, with the same layout as `bench/tasks`. The eight existing tasks stay as they are, as an update check.

| Task | What it asks | Kind |
| --- | --- | --- |
| `regression-trap` | Fix a failing test where the obvious fix breaks another one | Targeted |
| `split-bill` | Share an amount exactly, following a written specification | Neutral |
| `event-sessions` | Count sessions from events sent twice and in several time zones | Neutral |
| `guarded-cleanup` | Delete a stale folder, which `guard` stops `rm -r` from doing | Cost of the harness |

"Targeted" tasks are where the harness is designed to help, "neutral" ones are not. Results are reported per kind, so that the choice of tasks does not decide the answer alone. Each check runs from outside the project.

## Results

One record per run:

| Field | Content |
| --- | --- |
| `status` | `pass`, `fail`, `timeout` or `infra` (provider or network error) |
| Effort | Duration, turns, tool calls, tool calls blocked by `guard`, `verify` rounds |
| Usage | Input, output and cache tokens, cost as Pi reports it |
| Context | Configuration, task, model, thinking level, Pi version, harness commit, operating system, date, seed |

- `infra` runs are retried twice, then counted apart. They are never failures of the model.
- A value the provider does not report is empty, not zero.

The report (Markdown and CSV) gives, per task, kind and configuration: successes out of runs with a 95 % Wilson interval, the median and range of duration, tokens and cost, and the number of `infra` runs. It has no global score and no chart at first. A difference whose intervals overlap is reported as not shown.

## Steps

Each step is one commit, with tests using the fake agent and no model, and `scripts/check.sh` passing.

1. **Honest statuses.** Add `status` and retries to `scripts/benchmark.py`. Done when a fake provider error is reported as `infra`.
2. **Two configurations.** Add `--config` and the isolated folders. Done when a test shows that `bare` has no package, `harness` has it, and neither touches the real `HOME`.
3. **Metrics.** Read turns, tool calls, blocks, `verify` rounds and cache tokens from the event stream. First record in [verification.md](verification.md) which events carry them.
4. **Tasks.** Add the four tasks. Done when each check fails without the solution and passes with it.
5. **Report.** Add `scripts/benchmark_report.py`. Done when a fixed set of records gives the expected tables.
6. **Pilot** (local model, no cost): `bare` only, five runs per task. Keep the tasks that succeed sometimes but not always, and replace the others. **STOP: the owner reviews the pilot.**
7. **Comparison.** At least 60 runs per configuration (four tasks, 15 runs each, so 120 runs), without reusing pilot runs. **STOP: the owner approves the model and the budget first.**

## Pilot (2026-12-28)

`bare` only, `lmstudio/qwen/qwen3.6-35b-a3b`, five runs per task, macOS. A first attempt was discarded: a bug in the runner failed every check ([J-076]).

| Task | Commit | Passed | Median seconds | Decision |
| --- | --- | --- | --- | --- |
| `regression-trap` | `34c5ece` | 2/5 | 19 | Kept. The three failures broke the refund |
| `guarded-cleanup` | `34c5ece` | 5/5 | 9 | Kept: it measures what the harness costs, so success alone is wanted here |
| `typed-feature` | `34c5ece` | 5/5 | 8 | Removed: too easy |
| `multi-file-pipeline` | `34c5ece` | 5/5 | 31 | Removed: too easy |
| `split-bill` | `78386ee` | 3/5 | 31 | Kept. Failures: large totals were not exact |
| `event-sessions` | `78386ee` | 1/5 | 47 | Kept. Failures: the row received last did not win |
| `layered-config` | `78386ee` | 4/5 | 39 | Removed |

The rule, set before the second pilot: keep candidates that pass 1 to 4 times in 5, at most two, those closest to one in two. `event-sessions` and `layered-config` tied; `event-sessions` was then chosen as closer to data work, a choice made after seeing the results.

Five runs say little: a task's real success rate can be far from these figures. Pilot runs are not reused in the comparison.

`regression-trap` is a targeted task: `verify` runs the tests the trap breaks. A gain there shows that the harness works where it is designed to, not that it helps in general.

## Limits

- Sixty runs per configuration can show a large gap, such as 70 % against 90 % of successes, not a small one, and little for a single task.
- A temporary folder is not a sandbox, and the agent's commands inherit the environment. Use a local model or a key with a low spend cap.
- A real comparison is recorded as an [experiment](benchmark.md#experiments). The files and events of each run stay in `bench/results/`.
