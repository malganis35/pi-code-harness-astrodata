# pi-code-harness

A reproducible setup for the [Pi](https://pi.dev) coding agent. One repository installs and configures Pi the same way on macOS, WSL/Linux and native Windows, for Python data and AI development and for teaching.

> **Status: under construction.** Lots 1 to 3 are built, then permission rules, hooks and web search; most of it was never tried by hand. See the reports of [Lot 1](docs/lot1-report.md), [Lot 2](docs/lot2-report.md) and [Lot 3](docs/lot3-report.md), [docs/PROGRESS.md](docs/PROGRESS.md) and, in plain language, [JOURNAL.md](JOURNAL.md).

**New here?** Follow the [tutorial](docs/tutorial.md): install, then try every feature on a small example project.

## What it provides

| Feature | Details |
| --- | --- |
| Local models (LM Studio) and OpenRouter, with a privacy choice | [openrouter-privacy.md](docs/openrouter-privacy.md) |
| `/free-models`: the free models that answer now | [free-models.md](docs/free-models.md) |
| Risky actions confirmed or blocked (**not a sandbox**) | [guard.md](docs/guard.md), [SECURITY.md](SECURITY.md) |
| Your own allow, ask and deny rules, per user and per project (`/permissions`) | [permissions.md](docs/permissions.md) |
| Your own commands after an edit, before a run ends, or when Pi waits for you (`/hooks`) | [hooks.md](docs/hooks.md) |
| `/init`: writes a project's `AGENTS.md` (not if it only has a `CLAUDE.md`) | [tutorial.md](docs/tutorial.md) |
| `/rewind` brings files back (third-party, with limits) | [rewind.md](docs/rewind.md) |
| Review by a second, read-only Pi: `/review`, or the agent asks for it | [review.md](docs/review.md) |
| The model asks multiple-choice questions (third-party) | [ask-user.md](docs/ask-user.md) |
| `/plan`: a plan before any edit (third-party) | [plan-mode.md](docs/plan-mode.md) |
| The Python written is checked, errors go back to the agent | [verify.md](docs/verify.md) |
| `/explain` and `/learn` | [teach.md](docs/teach.md) |
| `/skill-gate`: a skill is scanned before Pi loads it | [skill-gate.md](docs/skill-gate.md) |
| Create a skill, check it and try it | [skill-creator.md](docs/skill-creator.md) |
| `/diff`, `/btw`, HTML pages | [diff.md](docs/diff.md), [btw.md](docs/btw.md), [html-artifact.md](docs/html-artifact.md) |
| Word, PowerPoint and Excel files | [office.md](docs/office.md) |
| Web search (DuckDuckGo) and a web browser | [web-access.md](docs/web-access.md) |
| A benchmark to compare models | [benchmark.md](docs/benchmark.md) |

The design is in [docs/architecture.md](docs/architecture.md); what was checked against the real Pi is in [docs/verification.md](docs/verification.md).

## Install

Install these first: Git (Git for Windows on Windows), Node.js 22.19 or later, [uv](https://docs.astral.sh/uv/). The browser also needs Google Chrome, and `/skill-gate` needs [SkillSpector](docs/skill-gate.md#setup). Then clone this repository and run:

```bash
./bootstrap.sh --dry-run     # macOS, WSL, Linux: shows what would happen
./bootstrap.sh
```

```powershell
.\bootstrap.ps1 -DryRun      # native Windows (tested by CI only, never on a personal machine)
.\bootstrap.ps1
```

If Windows refuses to run the script, use `powershell -ExecutionPolicy Bypass -File .\bootstrap.ps1`.

What it does, in order:

1. Checks the prerequisites above. It does not install them.
2. Keeps a Pi 1.12.0 or later that is already on `PATH`. Otherwise it installs Pi 1.12.0 from the locked list in [vendor/pi](vendor/pi) and writes the command to `~/.local/bin`. `--pinned-pi` (`-PinnedPi`) always uses 1.12.0.
3. Uses your chezmoi, or downloads a pinned one after a checksum check.
4. Creates `settings.json` and `AGENTS.md` in `~/.pi/agent` **only if they do not exist**, adds the [search and browser servers](docs/web-access.md) to `mcp.json`, and adds missing keys to `models.json` without replacing yours ([details](docs/openrouter-privacy.md)). It also restricts `~/.pi` and `~/.pi/agent` to your user (macOS, Linux).
5. Runs `pi install` for this clone and three pinned third-party packages ([rewind](docs/rewind.md), [questions](docs/ask-user.md), [plan mode](docs/plan-mode.md)), then `pi list` and `pi mcp list`.

Running it again is safe. It never asks for or stores a key.

**If you already have an older Pi in `~/.local/bin`** (the official installer puts a link there), the script stops instead of replacing it. Either update that Pi (`pi update`, which installs the latest release, not necessarily a tested one), or set `PI_HARNESS_BIN_DIR` to another folder and put that folder first on `PATH`.

The package is installed from your clone, so keep the folder. To use a fixed version ([how releases are made](docs/release.md)), clone it with `git clone --branch vX.Y.Z <repository-url>` (the first one is `v0.1.0`, which has an [OpenRouter privacy gap](docs/openrouter-privacy.md#what-the-extension-does) fixed in `0.1.1`), or have `--package git:<host>/<owner>/pi-code-harness@vX.Y.Z` install the package from it.

## First use

For OpenRouter, run `pi`, then `/login`, and set the [account-wide privacy setting](https://openrouter.ai/settings/privacy). For LM Studio:

```bash
PI_LMSTUDIO_MODEL=<model id> PI_LMSTUDIO_CONTEXT=<loaded context length> ./bootstrap.sh
```

OpenRouter is set to refuse data collection (`/privacy` shows what is in force); free models mostly need it, and you allow it explicitly ([details](docs/openrouter-privacy.md#allow-collection-to-use-free-models)). For a second LM Studio on another machine, see [docs/openrouter-privacy.md](docs/openrouter-privacy.md#what-gets-configured).

## Keep your settings in a file

Put the values of a machine in a file of your own, outside this repository, for example `~/.dotfiles/.picode.config`:

```bash
PI_LMSTUDIO_MODEL=<model id>
PI_LMSTUDIO_CONTEXT=<loaded context length>
PI_HARNESS_RTK=1
```

```bash
./bootstrap.sh --config ~/.dotfiles/.picode.config
```

On Windows: `.\bootstrap.ps1 -Config $HOME\.dotfiles\.picode.config`. The file is read, never run. Only the keys listed by `--help` are accepted, never an API key, and a variable already set in the environment wins.

`PI_HARNESS_RTK=1` shortens command output with [RTK](https://github.com/rtk-ai/rtk), which you install yourself; `0` turns it off, and leaving it out changes nothing. `RTK_DISABLED=1 pi` turns it off for one run. If you ran `rtk init --agent pi` before, delete `~/.pi/agent/extensions/rtk.ts`: it rewrites commands before the [guard](docs/guard.md) sees them.

## Check a machine

```bash
uv run scripts/doctor.py
```

It lists the tools, the Pi packages, extensions, MCP servers and models, the harness settings in the environment, and what looks wrong. It changes nothing; a key is only reported as present or absent. ✅ is fine, ➖ is absent but optional, ⚠️ is worth a look, ❌ needs you (`[OK]`, `[-]`, `[!]`, `[X]` where the terminal cannot show them); the exit code is 1 when something needs you. `--write-config` also writes the settings of the machine to `~/.dotfiles/.picode.config` (or to the file you name) for `--config`; `--force` replaces an existing file. Read the report before you share it: it names your packages and addresses.

## Uninstall

1. `pi remove <path of your clone>` (see `pi list`).
2. If the script installed Pi: delete `~/.local/bin/pi` (`pi.cmd` and `pi` on Windows) and the folder `~/.local/share/pi-code-harness` (`%LOCALAPPDATA%\pi-code-harness` on Windows).
3. The files in `~/.pi/agent` are yours; delete them only if you want to.

## Development

To let Pi edit this repository, start it with `PI_HARNESS_DEV=1` ([why](docs/guard.md#working-on-the-harness)).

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
