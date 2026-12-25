# Rules for working in this repository

Language: code, docs, commit messages and the journal in English. Talk to the owner in French.

## Setup (once per clone)

- `git config core.hooksPath scripts/hooks` then `npm ci`. The hook rejects a commit without `[J-NNN]` and exactly one new journal row.

## Commands

- `scripts/check.sh` runs every check (groups: python ts shell powershell bootstrap data secrets journal). Run it before each commit. CI runs the same script.
- `uv run pytest`, `uv run ruff check`, `uv run mypy` for Python only.
- Update the pinned Pi: `uv run python scripts/vendor_pi_lock.py <version>`, then the version in both bootstraps.
- `npm ci` once, then `npx tsc --noEmit` and `npx biome check` for TypeScript only.

## Non-negotiable rules

1. Never invent a Pi API, event, setting, flag or package. Check the installed version's docs and types, and record evidence in `docs/verification.md`.
2. Never touch the owner's real Pi configuration. Use a temporary `HOME` and `PI_CODING_AGENT_DIR`.
3. Python only through `uv` / `uvx`.
4. No secrets, keys, personal data, client names or machine-specific paths in any file or commit.
5. Do not copy third-party code before reading its license; pin it and log it in `THIRD_PARTY.md`. Never copy Anthropic's proprietary document skills.
6. Do not push, create remotes, publish packages or spend model credits without the owner's explicit approval.
7. Never weaken, skip or delete a test or check to make it pass.
8. Stop at every STOP gate and wait for the owner.

## Secrets

- The OpenRouter key is in the OS keychain (service `pi-openrouter`). Never print, read, log or paste it.
- Use `scripts/with-openrouter.sh <command>` to run something that needs it.
- Do not read `.env*`, `auth.json`, or private keys.

## Commits

- Format: `type(scope): summary [J-NNN]` (Conventional Commits).
- Every non-merge commit adds exactly one row to `JOURNAL.md`, written for non-technical readers: plain words, no file or function names. Its ID is the one in the commit message.
- Status in the journal is honest: `Done`, `Partial` or `Not tested`.

## Pi quirks learned the hard way

- `pi -p` hangs if stdin is left open. Always `< /dev/null` (or stdin ignored when spawned).
- OpenRouter per-model overrides are silently ignored if the model id is mistyped.
- A directory without `SKILL.md` scans as safe in SkillSpector; the gate must check for it.

## Where things are

- Plan and status: `docs/PROGRESS.md`. Evidence: `docs/verification.md`. Design: `docs/architecture.md`.
