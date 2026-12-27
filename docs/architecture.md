# Pi setup architecture

Last updated 2026-12-26. This page describes what the repository does today; what is only planned is marked as planned. The first version was a design proposal written in French before anything was tested. Where [verification.md](verification.md) contradicts this page, `verification.md` wins.

## Decisions

A single Git repository installs and configures Pi identically on macOS, WSL/Linux and native Windows. We add to Pi only what is actually useful, without cloning Claude Code.

| Topic | Choice |
| --- | --- |
| Models | LM Studio (local) and OpenRouter |
| Protection | Targeted confirmations |
| Distribution | Pi package (extensions, skills, prompts, themes) |
| Configuration files | chezmoi |
| Python | `uv` only |

## Repository and installation

The repository is both a Pi package and a machine installer.

```mermaid
flowchart TD
    A["Git repository · pi-code-harness"] --> B["Pi package<br/>extensions, prompts"]
    A --> C["User files in home/<br/>settings, models, MCP, AGENTS.md"]
    E["Third-party packages, pinned<br/>pi-rewind, ask-user-question, plan-mode"] --> D
    C -->|chezmoi| D["Pi on the machine<br/>macOS, Linux, Windows"]
    B -->|pi install| D
```

*What the bootstrap puts into Pi.*

```text
├── package.json          # "pi" manifest: the extensions and prompts Pi loads
├── extensions/           # guard, review, free-models, openrouter-privacy
├── prompts/              # init.md
├── home/                 # chezmoi source, applied to ~/.pi/agent (.chezmoiroot)
├── vendor/pi/            # locked dependency list of the pinned Pi
├── scripts/              # checks, benchmark runner, key wrapper
├── bench/                # benchmark tasks
├── tests/                # python, ts, integration (real Pi, fake servers), smoke, live
├── bootstrap.sh          # macOS, WSL, Linux
└── bootstrap.ps1         # native Windows (tested by CI only)
```

The bootstrap can be run again without breaking anything:

1. Check the prerequisites: Git, Node.js 22.19 or later, `uv`. It does not install them.
2. Keep a Pi 1.12.0 or later that is on `PATH`, otherwise install 1.12.0 from `vendor/pi`. The official installers are not used: they cannot pin a version.
3. Apply `home/` with chezmoi (downloaded and checksummed if missing). `create_` files are written only when absent; `modify_` adds missing keys and keeps the user's values, so a changed default does not reach an existing installation.
4. `pi install` the clone, then the two third-party packages, then `pi list` and `pi mcp list`.

It never asks for or stores a key.

A new safety extension must also be reloaded by name in `extensions/review/reviewer.ts`, because the reviewer starts with `--no-extensions`.

## Models

OpenRouter is built into Pi. The bootstrap adds to `~/.pi/agent/models.json` the OpenRouter privacy choice, and, only when asked through environment variables, two LM Studio providers: `lmstudio` (this machine) and `lmstudio-remote` (another machine, over plain HTTP). The context length must be the one loaded in LM Studio. Settings and variables: [openrouter-privacy.md](openrouter-privacy.md).

- **Local:** for everyday code and sensitive data.
- **OpenRouter:** for hard tasks and for machines with too little memory. `/free-models` offers the free models that answer ([free-models.md](free-models.md)).

## Features taken from Claude Code

| Need | Solution in Pi | Status |
| --- | --- | --- |
| `/compact`, `/clear` | Native: `/compact`, `/new` | Native |
| `/usage`, `/context` | Footer and `/session` | Native |
| Skills | Native, shared in `~/.agents/skills/` | Native |
| `/init` | `prompts/init.md` writes `AGENTS.md` | Done |
| Permissions | `guard` extension ([guard.md](guard.md)) | Done |
| `/rewind` | `pi-rewind` 0.5.1 ([rewind.md](rewind.md)) | Done |
| `/review` | Read-only second Pi ([review.md](review.md)) | Done |
| Multiple-choice questions | `rpiv-ask-user-question` 2.16.0 ([ask-user.md](ask-user.md)) | Done |
| Post-edit hook | `verify` extension, `ruff` through `uvx` ([verify.md](verify.md)) | Done |
| Diff, HTML artifacts, `/btw` | Own `/diff`, `/btw` and `html-artifact` skill | Done |
| Browser | `@playwright/mcp` 0.0.88 ([web-access.md](web-access.md)) | Done |
| Web search | Existing tools or packages, after review | Not adopted |
| Word, PowerPoint, Excel | Own skills: `python-docx`, `python-pptx`, `openpyxl` | Planned |
| Plan mode | `pi-plan-mode` 0.68.0 ([plan-mode.md](plan-mode.md)), not a sandbox | Done |
| Agents | Subagents to deepen the review (`pi-subagents` not adopted: too large to review) | Planned |

## Targeted confirmations

The `guard` extension intercepts the `tool_call` event, including calls from Codemode and MCP tools, and asks for confirmation or blocks. Without an interface (`pi -p`), what would be confirmed is blocked. It reads commands behind the `rtk` prefix like the commands themselves. The full list of rules and gaps is in [guard.md](guard.md).

⚠️ This filter reduces accidents; it does not isolate the agent: a script can get around it. For an untrusted repository or unattended work, use a container.

## Skills: creation and control

**Planned, not built.**

We adapt `skill-creator`, and every new or modified skill goes through SkillSpector before it is activated.

### Adapting skill-creator

| In the original version | In Pi |
| --- | --- |
| `claude -p` | `pi -p` |
| Test and grading subagents | `pi-subagents` |
| `python -m scripts.…` | `uv run python -m scripts.…` |
| `open`, `nohup`, `kill` | Static HTML report (`--static`), Windows-compatible |

Check the license in the skill folder before copying it.

### Controlling skills

1. Every skill created or imported lands in `~/.agents/skills-quarantine/`, outside what Pi loads.
2. The `skill-gate` extension itself runs `skillspector scan <folder> --format json`. The model cannot skip this step.
3. Score 0 to 20: activate. 21 to 50: confirm. Above 50, or incomplete scan: block.
4. A subagent with no write, shell or network tool re-reads the skill and comments on the report. It cannot lift a block, because the content being reviewed may try to manipulate it.
5. The fingerprint of the approved folder is recorded. At startup, any skill missing from the registry or modified is reported.

Installation: `uv tool install --python 3.13 git+https://github.com/NVIDIA/skillspector.git`, pinning a version in the bootstrap. `--no-llm` keeps the content local, but the scan is then static only.

To verify: the `openai_compatible` mode with LM Studio and OpenRouter, and whether an unapproved skill can be prevented from loading. TypeScript extensions run code and still need a manual review.

References: [skill-creator](https://github.com/anthropics/claude-plugins-official/blob/main/plugins/skill-creator/skills/skill-creator/SKILL.md), [SkillSpector](https://github.com/NVIDIA/SkillSpector).

## Development and teaching

`/rewind` and `/review` exist. `/rewind` comes from a third-party package and has a known limit: starting a session deletes the checkpoints of earlier ones in the same repository. Rewinding does not replace commits.

`/review` collects the uncommitted changes, or the branch compared with a base, and gives them to a fresh Pi limited to read tools, with the project's `REVIEW.md` if there is one. It fixes nothing by itself.

Planned:

| Addition | Implementation |
| --- | --- |
| End-of-task verification | `verify` runs `ruff`, `mypy` and `pytest` through `uv run`, sends errors back to the agent, with a limited number of attempts. Done ([verify.md](verify.md)) |
| `/explain`, `/learn` | Explain code choices, or leave a part to write; based on the `preset.ts` example. Done ([teach.md](teach.md)) |
| Student profile | Lightweight package: guardrails and learning mode |
| Course review | A variant of `/review` that uses a grading scale; the grade remains the teacher's |

A step-by-step [tutorial](tutorial.md) covers the existing features.

## Harness reliability

The benchmark comes first: it tells whether an addition improves or degrades the agent.

### Benchmark

`scripts/benchmark.py` replays eight small tasks with `pi -p` and records success, duration, cost and tokens ([benchmark.md](benchmark.md)). It has been tested with a fake agent; no full real run yet.

### Privacy and costs

- **By default, OpenRouter providers may keep what Pi sends and train on it** (owner decision, 2026-12-26, so that free models can be used). The original design required `"deny"`. Do not use OpenRouter for customer or student data; use the local model.
- A `"deny"` set in `models.json` is applied to both OpenRouter protocols, thanks to the `openrouter-privacy` extension ([openrouter-privacy.md](openrouter-privacy.md)).
- The OpenRouter key carries a spending cap.

### Models and context

- Declare in `contextWindow` the window actually loaded in LM Studio, otherwise compaction may come too late.
- A short `AGENTS.md`; details go into skills loaded on demand.
- Every extension or MCP server must justify its place.

### Updates

1. Pin the versions of Pi and of the packages. One dependency of the question package and one of the plan mode package are not pinned ([THIRD_PARTY.md](../THIRD_PARTY.md)).
2. Update deliberately, then replay the benchmark.
3. Put a Git tag on every validated state, so it can be restored (no tag yet).

## Roadmap

Steps and checks for Lots 2 and 3: [roadmap.md](roadmap.md).

- [x] Lot 1: bootstrap, models, `guard`, `/init`, `/rewind`, `/review`, benchmark runner, privacy, pinned versions ([report](lot1-report.md))
- [x] Lot 2: skill control, end-of-task verification, teaching modes, `ruff` hook, web, browser, diff, artifacts (done: skill control, end-of-task verification, teaching modes, diff, `/btw`, HTML artifacts, `ruff` hook, multiple-choice questions, additions to Lot 1)
- [ ] Lot 3: office skills, adapted skill-creator, agents, student profile (plan mode is done)

Not verified yet:

- [ ] `guard` with the `powershell` tool on Windows, and the installation on a personal Windows machine (CI installs it on a Windows runner).
- [ ] The GitLab pipeline: no result has been checked. The GitHub pipeline passes on Linux, macOS and Windows ([ci.md](ci.md)).
- [ ] The features on screen with a real model (see [PROGRESS.md](PROGRESS.md)).

## Sources

- [Pi commands](https://pi.dev/docs/latest/slash-commands)
- [Models](https://pi.dev/docs/latest/models)
- [MCP](https://pi.dev/docs/latest/mcp)
- [Windows](https://pi.dev/docs/latest/windows)
- [Pi packages](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/packages.md)
- [dandjo/pi.dev-extensions](https://github.com/dandjo/pi.dev-extensions)
