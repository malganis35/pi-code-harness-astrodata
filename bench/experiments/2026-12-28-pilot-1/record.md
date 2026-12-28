# pilot-1

Date: 2026-12-28

See [the numbers](report.md).

## Question

Do the first four tasks sometimes pass and sometimes fail with Pi alone?

## Hypothesis

Not recorded before the run.

## Conclusion

One task separates runs, two are too easy, one behaves as intended.

`typed-feature` and `multi-file-pipeline` passed 5 times in 5 and were removed. `guarded-cleanup` is kept although it always passes: it measures what the harness costs.

An earlier attempt was invalid: a bug in the runner failed every check. Its results were deleted and are not recorded here.

## Limits

Five runs per task say little.

## Next

Replace the easy tasks with harder ones: see [pilot 2](../2026-12-28-pilot-2/record.md).
