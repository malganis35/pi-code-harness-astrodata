# Contributing

## Before you start

- Read [docs/architecture.md](docs/architecture.md) and [docs/verification.md](docs/verification.md).
- Every extension, skill or MCP server must justify its place: say what it does that Pi does not already do.

## Workflow

1. Write the test or check first and watch it fail where that makes sense.
2. Implement the smallest change that satisfies it.
3. Run `scripts/check.sh`. It must pass with no skipped or weakened check.
4. Update the docs, `docs/PROGRESS.md` and `JOURNAL.md`.
5. Commit with `type(scope): summary [J-NNN]` (Conventional Commits).

## Setup

```bash
git config core.hooksPath scripts/hooks   # commit-msg hook: subject format, [J-NNN], one journal row
npm ci
```

`scripts/check.sh` runs everything. To run groups only: `scripts/check.sh python ts shell powershell bootstrap data secrets journal` (`bootstrap` needs the network). Set `CHECK_BASE=<ref>` to limit the journal check to `<ref>..HEAD` and to compare the coverage floor with that ref. Set `CI=1` to make a missing optional tool (for example `pwsh`) a failure instead of a warning.

Coverage floors live in `coverage-floor.json`. They may be raised, never lowered; the check compares against the committed version.

## The journal

`JOURNAL.md` is read by people who do not code. Each commit adds exactly one row, in the same commit, with the next sequential ID (`J-001`, `J-002`, ...). Use plain words, at most two short sentences per cell, and no file or function names. Status is `Done`, `Partial` or `Not tested`, and it must be honest. CI fails if a non-merge commit has no ID or no matching row.

## Third-party code

Before reusing any code, read its license and source, pin its version and record it in [THIRD_PARTY.md](THIRD_PARTY.md). If the license is unclear or incompatible, do not reuse it.

## Secrets

Never commit keys, tokens, personal data, client names or machine-specific paths. `gitleaks` runs in `check.sh` and in CI.
