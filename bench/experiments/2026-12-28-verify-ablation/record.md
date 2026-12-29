# verify-ablation

Date: 2026-12-28

See [the numbers](report.md).

## Question

Does verify help, and does limiting it to errors change anything?

## Hypothesis

Decision rule fixed before the runs: what verify adds is kept only if a variant succeeds more often than harness-no-verify (95 % intervals that do not overlap). If all are equal, the hint after an edit goes first. harness is the corrected version (errors only), harness-all-rules the previous one. Expected: fewer UTC crashes on event-sessions with errors only, no clear gain elsewhere.

## Conclusion

No variant of `verify` succeeds more often than no `verify` at all, so by the rule above the hint after an edit should go. The end checks show a small, real mechanism that these numbers are too few to prove.

| Passed | `harness` (errors only) | `harness-all-rules` (before) | `harness-no-verify` |
| --- | --- | --- | --- |
| `regression-trap` | 15/15 | 15/15 | 12/15 |
| `split-bill` | 10/15 | 11/15 | 13/15 |
| `event-sessions` | 2/15 | 3/15 | 2/15 |
| All | 27/45 | 29/45 | 27/45 |
| Median seconds, all runs | 53 | 64 | 54 |
| Median tokens, all runs | 38,550 | 56,480 | 33,300 |

No pair of intervals is apart.

- **The correction removes the crash, not the failures.** `datetime.datetime` has no attribute `UTC` ended 6 of 15 `event-sessions` runs with all rules and none with errors only. The runs then fail on the other points of the task: success stays at 2 or 3 of 15.
- **The hint after an edit**: the corrected version added one to 10 of 45 runs. No effect on success is visible.
- **The end checks**: they sent work back in 3 of 15 `regression-trap` runs in each variant that has them, on the broken refund test, and all 6 then passed. Without `verify`, 3 of 15 runs failed: 2 left that same test broken after running only the invoice tests, 1 stopped before editing anything.
- **The gain on `regression-trap` is mostly not `verify`**: 12 of 15 without it, against 2 of 15 for `bare` in the [earlier comparison](../2026-12-28-with-and-without-harness/record.md) (another commit, so only a hint).

## Limits

- One local model, three tasks, 15 runs each: a difference of 3 runs in 15 cannot be told from chance.
- Pooling the two variants with end checks (30/30 against 12/15) was decided after seeing the results: it is a lead, not a result.
- Only `regression-trap` has a `pyproject.toml`: the end checks never ran on the two other tasks.
- Three or four runs stopped after one or two turns, without doing the task, with and without `verify`.
- The score measures behaviour, not code quality: a cleaner file thanks to `ruff` would not show.

## Next

Owner's decision: remove the hint after an edit. Keep the end checks for now, and judge them on more tasks that have their own tests.

Done on 2026-12-29: the hint is removed.
