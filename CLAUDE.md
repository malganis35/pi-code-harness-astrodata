# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Rules for working in this repository

Language: code, docs, commit messages and the journal in English. Talk to the owner in French.

## Setup (once per clone)

- `git config core.hooksPath scripts/hooks` then `npm ci`. The hook rejects a commit without `[J-NNN]` and exactly one new journal row.

## Commands

- `scripts/check.sh` runs every check (groups: python ts shell powershell bootstrap data secrets journal). Run it before each commit. CI runs the same script.
- `uv run pytest`, `uv run ruff check`, `uv run mypy` for Python only.
- Update the pinned Pi: `uv run python scripts/vendor_pi_lock.py <version>`, then the version in both bootstraps, `package.json`, `tests/python/test_bootstrap.py`, `tests/smoke/smoke_bootstrap.py` and `THIRD_PARTY.md`.
- Release: `scripts/release.py prepare`, then `tag` once CI passes ([docs/release.md](docs/release.md)). Never move a published tag.
- `npm ci` once, then `npx tsc --noEmit` and `npx biome check` for TypeScript only.
- One Python test: `uv run pytest tests/python/test_bootstrap.py -k <name>`.
- One TypeScript test: `node --test --test-name-pattern='<name>' tests/ts/guard-rules.test.ts`.
- One end-to-end test (real Pi, fake model server): `uv run python tests/integration/guard.py`.
- Without `pwsh` locally, PowerShell files are only warned about, not linted; CI lints them.

## Architecture

The repository is both a Pi package and a machine installer.

- **Pi package**: `package.json` (`pi.extensions`, `pi.prompts`, `pi.skills`) declares what Pi loads from a clone. A new extension must be listed there.
- **Installer**: `bootstrap.sh` / `bootstrap.ps1` install Pi (from the lock in `vendor/pi`), run chezmoi, then `pi install` the clone and `pi-rewind`. Keep both scripts in step.
- **User files**: `home/` is the chezmoi source (`.chezmoiroot`). `create_` files are written only if absent; `modify_` adds missing keys and keeps the user's values, so a changed default does not reach existing installations.
- **Tests**: `tests/python` and `tests/ts` are unit tests; `tests/integration` runs the real Pi against fake servers; `tests/smoke` runs the real bootstrap (network); `tests/live` calls real providers and is run by hand by the owner.
- Python coverage is measured on `scripts/` only. Floors in `coverage-floor.json` only go up.

Cross-file traps:

- `extensions/review/reviewer.ts` starts a second Pi with `--no-extensions` and reloads `guard` and `openrouter-privacy` by name: a new safety extension must be added there.
- Integration tests copy only `extensions/`, `prompts/`, `skills/` and `package.json` (`install_package`): a new resource folder must be added.
- OpenRouter defaults to `data_collection: "deny"`; `"allow"` is opt-in through `PI_OPENROUTER_DATA_COLLECTION` (owner decision, 2026-12-28).
- Text files are LF everywhere except `*.ps1`: the Windows CI depends on it.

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
