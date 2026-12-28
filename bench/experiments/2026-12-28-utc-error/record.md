# utc-error

Date: 2026-12-28

See [the numbers](report.md).

## Question

Where does the datetime UTC error of event-sessions with the harness come from?

## Hypothesis

The model writes datetime.UTC after importing the datetime class, and does not run its code before it stops. What the harness adds pushes it to that spelling.

## Conclusion

The error comes from the harness: `verify` relays a `ruff` hint after each edit, and the model applies it wrongly.

1. The model writes valid code with `timezone.utc`.
2. `ruff` 0.17.8, with no configuration in the project, reports `UP017 Use datetime.UTC alias`. `verify` adds this to the result of the edit. All 10 runs received it.
3. `datetime.UTC` means the module. The model had written `from datetime import datetime`, so in its code it is the class, which has no `UTC`.
4. `ruff check` accepts this wrong code: nothing tells the model unless it runs it.

4 of 10 runs ended with this error. In those, the model ran `pytest` in a project with no tests, and `ruff`, and stopped. Other runs hit the error when they ran their code, and repaired it.

Reproduced without the agent: `ruff check --isolated` reports `UP017` on the valid code and passes the broken one.

The hypothesis was partly right: the spelling and the missing run are confirmed, and what the harness adds is this hint.

## Limits

One task and one model. The task passed 3 times in 10 here and 0 in 15 in the comparison: the intervals overlap, and 0 in 15 did not mean the model cannot do it.

The comparison without the harness was not run again: the error never appeared there in 15 runs, where no `ruff` hint is given. A user-level `ruff` configuration would change which hints appear.

## Next

Decide whether `verify` should report only errors (rules `E` and `F`) in a project with no `ruff` configuration, then measure again.
