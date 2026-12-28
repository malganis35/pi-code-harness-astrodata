# Benchmark

Eight small tasks, to compare models and to check that an update did not make things worse. For each: success, duration, cost and tokens.

```sh
uv run python scripts/benchmark.py --model lmstudio/<model-id> --out bench/results/local.json
scripts/with-openrouter.sh uv run python scripts/benchmark.py --model openrouter/<model-id> --max-cost 0.50
```

It runs the `pi` on your `PATH` with your configuration, so install the harness first (the `init-instructions` task needs `/init`). `--task NAME` runs one task, `--repeat N` runs each task several times, `--timeout` limits each one.

To compare models on `/init` without touching your Pi configuration:

```sh
scripts/with-openrouter.sh tests/live/benchmark_init.sh openrouter/anthropic/claude-haiku-4.5 openrouter/qwen/qwen3-coder
```

That script refuses data collection by default. For free models, put `PI_OPENROUTER_DATA_COLLECTION=allow` in front of the command ([openrouter-privacy.md](openrouter-privacy.md)).

Results go to `bench/results/` (not versioned).

## With and without the harness

```sh
uv run python scripts/benchmark.py --model lmstudio/<model-id> --config bare --config harness --repeat 5 --out bench/results/compare.json
```

`--config` runs Pi in temporary folders, never in your configuration:

| Name | Content |
| --- | --- |
| `bare` | A `models.json` only |
| `harness` | The same, plus a copy of this package, the three packages the bootstrap installs and the global instructions |

Two more configurations are `harness` with one part changed, to measure [verify](verify.md): `harness-no-verify` sets `PI_VERIFY=0`, and `harness-all-rules` puts an empty `ruff.toml` in the temporary home, so that `verify` passes on all of ruff's default rules. Without `bare` in the results, the report compares each against `harness-no-verify`.

All get `--approve`, `--no-mcp` (so no browser or web search), the same `--thinking`, `--context-window` and `--max-tokens`. The order is shuffled (`--seed`). `harness` downloads the three packages from npm.

The results also give, per run, the turns, the tool calls, the calls blocked by `guard`, the `verify` rounds and the cache tokens. A value nothing reported is empty.

The comparison has its own tasks, in `bench/compare-tasks` (`--tasks-dir bench/compare-tasks`):

| Task | What it asks | Kind |
| --- | --- | --- |
| `regression-trap` | Fix a failing test where the obvious fix breaks another one | targeted |
| `split-bill` | Share an amount exactly, following a written specification | neutral |
| `event-sessions` | Count sessions from events sent twice and in several time zones | neutral |
| `guarded-cleanup` | Delete a stale folder, which `guard` stops `rm -r` from doing | cost |

"Targeted" tasks are where the harness is designed to help, "neutral" ones are not.

## Report

```sh
uv run python scripts/benchmark_report.py bench/results/compare.json --out report.md --csv report.csv
```

Per task, per kind and overall, for each configuration: successes with their 95 % Wilson interval, the median and range of duration, tokens, cost, turns, blocks and `verify` rounds, and the provider errors, which are left out of the rates. A difference is shown only when the intervals do not overlap. Files that differ in model, settings, commit, Pi version or system are refused.

## Before a real run

- **A paid model costs money.** `--max-cost` stops before the next task once the total passes it; the task in progress can go beyond. Set a spend cap on the key too.
- **The agent runs commands on your machine**, in a temporary folder. That is not a sandbox. `guard` stays on, and blocks what it would ask you to confirm.
- The check of a task runs code the model wrote. It gets no environment variable that looks like a key.

## Tasks

| Task | What it asks |
| --- | --- |
| `fix-bug` | Fix an off-by-one |
| `join-duplicates` | Fix a total inflated by a join |
| `write-function` | Write `slugify` from a description |
| `rename` | Rename a function everywhere |
| `clean-csv` | Clean and deduplicate a CSV file |
| `move-secret` | Move a hard-coded key to an environment variable |
| `find-in-code` | Find a value and report where it is |
| `init-instructions` | Run `/init`; fails on the known wrong install command |

## Reading results

Each run is `pass`, `fail`, `timeout` or `infra`. `infra` is an error of the provider or the network (rate limit, missing credit, no connection): it is retried (`--retries`, `--retry-wait`) and says nothing about the model.

One run per task is a sample, not a measure: models vary between runs. The tasks are small, so passing them does not show that a model can handle a real project.

A new task is a folder in `bench/tasks` with `prompt.md`, `files/`, `check.py` and `solution/`; the tests require the check to fail without the solution and pass with it.

To compare Pi with and without the harness, see the [plan](benchmark-plan.md) and the [comparison of 2026-12-28](../bench/experiments/2026-12-28-with-and-without-harness/record.md).

## Experiments

A benchmark worth reading again is recorded in [bench/experiments](../bench/experiments/README.md), with its question, hypothesis, results and conclusion.

```bash
uv run python scripts/experiment.py run my-question \
  --question "What do I want to know?" --hypothesis "What I expect, and why." \
  -- --model lmstudio/qwen/qwen3.6-35b-a3b --tasks-dir bench/compare-tasks \
     --config bare --config harness --repeat 15 --pi "$PWD/node_modules/.bin/pi"
```

After `--` come the options of the benchmark above. The command creates the folder, runs, writes the results and the report, and updates the index. Then:

1. Read the report, then write the conclusion, the limits and the next step in `record.md`. No tool writes them: the numbers alone do not say why.
2. Run `uv run python scripts/experiment.py index` and commit the folder.

Until a conclusion is written, the index shows the experiment as open. `scripts/check.sh` fails when the index is out of date or a record holds a path of your machine.

The files the agent wrote and the events of each run are kept in `bench/results/` (`project.tar.gz` and `events.jsonl`), which is not versioned: they stay on the machine that ran them.

`experiment.py import NAME RESULT.json` records a result made with `benchmark.py --out`.
