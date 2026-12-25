# pi-code-harness

A reproducible setup for the [Pi](https://pi.dev) coding agent. One repository installs and configures Pi the same way on macOS, WSL/Linux and native Windows, for Python data and AI development and for teaching.

> **Status: under construction.** Nothing is installable yet. Progress is tracked in [docs/PROGRESS.md](docs/PROGRESS.md) and, in plain language, in [JOURNAL.md](JOURNAL.md).

## What it will provide

- Models: LM Studio (local) and OpenRouter.
- Targeted confirmations (a `guard` extension). It reduces accidents; it is **not a sandbox**, see [SECURITY.md](SECURITY.md).
- Review, rewind, a task benchmark, controlled skills, teaching modes.
- The full design is in [docs/architecture.md](docs/architecture.md); what was checked against the real Pi is in [docs/verification.md](docs/verification.md).

## Install

Not available yet (planned for Step 1.2). The target is one bootstrap script per platform: `bootstrap.sh` (macOS, WSL, Linux) and `bootstrap.ps1` (native Windows).

## First use

Not available yet.

## Uninstall

Not available yet.

## Development

Requirements: Git, Node.js 22.19 or later, [uv](https://docs.astral.sh/uv/), Bash (Git Bash on Windows).

```bash
git config core.hooksPath scripts/hooks   # journal rules checked at commit time
npm ci                                    # TypeScript tooling (pinned)
scripts/check.sh                          # the single quality entry point, same as CI
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the commit and journal rules and [docs/ci.md](docs/ci.md) for the pipelines.

## Secrets

No key is ever stored in this repository. The OpenRouter key lives in the operating system keychain and is injected for one command by `scripts/with-openrouter.sh`. Details in [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE). Third-party components are listed in [THIRD_PARTY.md](THIRD_PARTY.md).
