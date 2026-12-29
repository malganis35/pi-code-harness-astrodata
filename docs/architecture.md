# Pi setup architecture

Last updated 2026-12-29. This page describes what the repository does today; what is only planned is marked as planned. The first version was a design proposal written in French before anything was tested. Where [verification.md](verification.md) contradicts this page, `verification.md` wins.

## Decisions

A single Git repository installs and configures Pi identically on macOS, WSL/Linux and native Windows. We add to Pi only what is actually useful, without cloning Claude Code.

| Topic | Choice |
| --- | --- |
| Models | LM Studio (local) and OpenRouter |
| Protection | Targeted confirmations, plus your own allow, ask and deny rules |
| Distribution | Pi package (extensions, skills, prompts, themes) |
| Configuration files | chezmoi |
| Python | `uv` only |

## Repository and installation

The repository is both a Pi package and a machine installer.

```mermaid
flowchart TD
    A["Git repository · pi-code-harness"] --> B["Pi package<br/>extensions, prompts, skills"]
    A --> C["User files in home/<br/>settings, models, MCP, AGENTS.md"]
    E["Third-party packages, pinned<br/>pi-rewind, ask-user-question, plan-mode"] --> D
    C -->|chezmoi| D["Pi on the machine<br/>macOS, Linux, Windows"]
    B -->|pi install| D
    D -->|MCP, through npx| F["Browser server<br/>Playwright MCP"]
    D -->|MCP, through uvx| G["Search server<br/>DuckDuckGo MCP"]
```

*What the bootstrap puts into Pi.*

```text
├── package.json          # "pi" manifest: the extensions, prompts and skills Pi loads
├── extensions/           # guard, review, free-models, openrouter-privacy,
│                         # verify, teach, skill-gate, diff, btw, hooks, rtk (opt-in)
├── prompts/              # init.md
├── skills/               # html-artifact, word, powerpoint, excel,
│                         # skill-creator
├── home/                 # chezmoi source, applied to ~/.pi/agent (.chezmoiroot);
│                         # .chezmoitemplates/ holds the MCP servers
├── vendor/pi/            # locked dependency list of the pinned Pi
├── scripts/              # checks, machine check-up, benchmark runner, key wrapper
├── bench/                # benchmark tasks
├── tests/                # python, ts, integration (real Pi, fake servers), smoke, live
├── bootstrap.sh          # macOS, WSL, Linux
└── bootstrap.ps1         # native Windows (tested by CI only)
```

The bootstrap can be run again without breaking anything:

1. Check the prerequisites: Git, Node.js 22.19 or later, `uv`. It does not install them.
2. Keep a Pi 1.12.0 or later that is on `PATH`, otherwise install 1.12.0 from `vendor/pi`. The official installers are not used: they cannot pin a version.
3. Apply `home/` with chezmoi (downloaded and checksummed if missing). `create_` files are written only when absent; `modify_` adds missing keys (`models.json`) or the search and browser servers (`mcp.json`) and keeps the user's values, so a changed default does not reach an existing installation.
4. `pi install` the clone, then the three third-party packages, then `pi list` and `pi mcp list` (a server that does not connect only gives a warning).
5. Only when `PI_HARNESS_RTK` is set: turn the rtk rewrite on (`1`) or off (`0`).

It never asks for or stores a key.

Your own [permission rules](permissions.md) and [hooks](hooks.md) are not installed by the bootstrap: you write them in `~/.pi/agent/harness.json`, and a project may add rules in `.pi/harness.json`. What you have accepted is recorded next to the first file.

A new safety extension must also be reloaded by name in `extensions/review/reviewer.ts`, because the reviewer starts with `--no-extensions`.

## Checking a machine

`scripts/doctor.py` reads the agent folder and the environment, asks each tool for its version and asks LM Studio on this machine which models are loaded. It reports what is fine, what is worth a look and what needs the user, and exits 1 in the last case. It never opens `auth.json`, never prints a key, and strips passwords from addresses. With `--write-config` it writes the file that `--config` reads, so that one machine's settings can be reused on another. It needs `uv`, so it cannot diagnose its absence on a new machine: the bootstrap does.

## Models

OpenRouter is built into Pi. The bootstrap adds to `~/.pi/agent/models.json` the OpenRouter privacy choice, and, only when asked through environment variables, two LM Studio providers: `lmstudio` (this machine) and `lmstudio-remote` (another machine, over plain HTTP). The context length must be the one loaded in LM Studio. Settings and variables: [openrouter-privacy.md](openrouter-privacy.md).

Both bootstraps read the same settings from a file with `--config` (`-Config`), as text, against a list of accepted keys. `PI_HARNESS_RTK=1` writes `~/.pi/agent/rtk-rewrite`, which turns on `extensions/rtk.ts`. That extension must stay the last one listed in `package.json`, so that the guard and the hooks judge the command before it is rewritten.

- **Local:** for everyday code and sensitive data.
- **OpenRouter:** for hard tasks and for machines with too little memory. `/free-models` offers the free models that answer ([free-models.md](free-models.md)); most need data collection, which you have to allow.

## Features taken from Claude Code

| Need | Solution in Pi | Status |
| --- | --- | --- |
| `/compact`, `/clear` | Native: `/compact`, `/new` | Native |
| `/usage`, `/context` | Footer and `/session` | Native |
| Skills | Native, shared in `~/.agents/skills/` | Native |
| `/init` | `prompts/init.md` writes `AGENTS.md` | Done |
| Permissions | `guard` extension ([guard.md](guard.md)), with your own rules ([permissions.md](permissions.md)) | Done |
| `/rewind` | `pi-rewind` 0.5.1 ([rewind.md](rewind.md)) | Done |
| `/review` | Read-only second Pi ([review.md](review.md)) | Done |
| Multiple-choice questions | `rpiv-ask-user-question` 2.16.0 ([ask-user.md](ask-user.md)) | Done |
| Post-edit hook | Your own command ([hooks.md](hooks.md)); the built-in `ruff` check was removed, it showed no benefit | Done |
| Diff, HTML artifacts, `/btw` | Own `/diff`, `/btw` and `html-artifact` skill | Done |
| Browser | `@playwright/mcp` 0.0.88 ([web-access.md](web-access.md)) | Done |
| Web search | `duckduckgo-mcp-server` 0.8.0 ([web-access.md](web-access.md)) | Done, each search confirmed |
| Word, PowerPoint, Excel | Own skills: `python-docx`, `python-pptx`, `openpyxl` ([office.md](office.md)) | Done |
| Plan mode | `pi-plan-mode` 0.68.0 ([plan-mode.md](plan-mode.md)), not a sandbox | Done |
| Agents | `review_change`: the agent can call a read-only second Pi ([review.md](review.md)); no general subagents (`pi-subagents` not adopted: too large to review) | Done for review |

## Targeted confirmations

The `guard` extension intercepts the `tool_call` event, including calls from Codemode and MCP tools, and asks for confirmation or blocks. Without an interface (`pi -p`), what would be confirmed is blocked. It reads commands behind the `rtk` prefix like the commands themselves. The full list of rules and gaps is in [guard.md](guard.md).

The agent cannot write to the folder the harness is loaded from, unless Pi was started with `PI_HARNESS_DEV=1`, nor to a `.pi/harness.json`.

Each web search is confirmed. The browser server's tool that runs any code, the tools declared by web pages, and the search server's page-reading tools are hidden ([web-access.md](web-access.md)).

⚠️ This filter reduces accidents; it does not isolate the agent: a script can get around it. For an untrusted repository or unattended work, use a container.

## What runs when

| Moment | Extension | What it does |
| --- | --- | --- |
| A session starts | `skill-gate`, `teach`, `guard`, `hooks`, `openrouter-privacy` | Names skills that are blocked or unchecked; restores the teaching mode; reads your rules and hooks; wraps the OpenRouter provider |
| Your first request | `guard`, `hooks` | Shows new `allow` rules and new or changed hooks, to accept or not |
| A request is sent | `teach`, `openrouter-privacy` | Adds the teaching instructions; applies the OpenRouter choice, or blocks the request if `models.json` is rejected |
| The model calls a tool | `guard`, `skill-gate` | Applies the built-in protections and your rules; refuses the files of a blocked skill |
| The model calls `review_change` | `review` | Starts the read-only second Pi on the diff, twice per request at most |
| A Python file was edited | `verify` | Notes it, to check before the end |
| An event you set a hook on | `hooks` | Runs your command, once you accepted it ([hooks.md](hooks.md)) |
| The agent is about to stop | `verify` | Runs `ruff`, `mypy`, `pytest`; sends failures back, 3 times at most |
| You type a command | `review`, `diff`, `btw`, `free-models`, `guard`, `hooks` | Read-only views and side questions; `/permissions`, `/hooks` and `/privacy` show what is in force |

## Skills: control and creation

A skill waits in `~/.agents/skills-quarantine/`, which Pi does not load. `/skill-gate` scans a copy of it with SkillSpector (static scan, nothing leaves the machine): score 0 to 20 activates it, 21 to 50 asks you, above 50 or any doubt blocks it. The fingerprint of an approved skill is recorded, and a modified skill is blocked. Details and gaps: [skill-gate.md](skill-gate.md). The static scan is weak against plain instructions.

Not built: the second reading by a read-only subagent, the scanner in the bootstrap.

Creating a skill: [skill-creator.md](skill-creator.md) writes into the quarantine, checks the form, and tries an approved skill with `pi -p`, with and without it, each run in a new folder (empty, or a copy of a project folder without secrets or links). Written from scratch (owner decision, 2026-12-27): the original was not adapted.

## Development and teaching

`/rewind` and `/review` exist. `/rewind` comes from a third-party package and has a known limit: starting a session deletes the checkpoints of earlier ones in the same repository. Rewinding does not replace commits.

`/review` collects the uncommitted changes, or the branch compared with a base, and gives them to a fresh Pi limited to read tools, with the project's `REVIEW.md` if there is one. It fixes nothing by itself. The agent can start the same review with its `review_change` tool, twice per request at most.

Also built: the checks of the Python written ([verify.md](verify.md)) and the teaching modes ([teach.md](teach.md)).

Planned:

| Addition | Implementation |
| --- | --- |
| Course review | A variant of `/review` that uses a grading scale; the grade remains the teacher's |

A step-by-step [tutorial](tutorial.md) covers the features.

## Harness reliability

The benchmark comes first: it tells whether an addition improves or degrades the agent.

### Benchmark

`scripts/benchmark.py` replays eight small tasks with `pi -p` and records success, duration, cost and tokens ([benchmark.md](benchmark.md)). It has been tested with a fake agent; no full real run yet.

### Privacy and costs

- **By default, `data_collection: "deny"`** (owner decision, 2026-12-28): OpenRouter only uses providers that do not keep what Pi sends. Allowing it, to use free models, is explicit (`PI_OPENROUTER_DATA_COLLECTION=allow`). Installations made between 2026-12-26 and then keep `"allow"` until changed.
- The `openrouter-privacy` extension wraps the OpenRouter provider: the choice of `models.json`, or `"deny"`, goes on both protocols, nothing is sent when Pi rejects the file, and `/privacy` shows what is in force ([openrouter-privacy.md](openrouter-privacy.md)).
- The OpenRouter key carries a spending cap.

### Models and context

- Declare in `contextWindow` the window actually loaded in LM Studio, otherwise compaction may come too late.
- A short `AGENTS.md`; details go into skills loaded on demand.
- Every extension or MCP server must justify its place.

### Updates

1. Pin the versions of Pi and of the packages. One dependency of the question package and one of the plan mode package are not pinned ([THIRD_PARTY.md](../THIRD_PARTY.md)).
2. Update deliberately, then replay the benchmark.
3. Tag each validated state as a release `vX.Y.Z`, never moved afterwards ([release.md](release.md); the first one is `v0.1.0`).

## Roadmap

Steps and checks for Lots 2 and 3: [roadmap.md](roadmap.md).

- [x] Lot 1: bootstrap, models, `guard`, `/init`, `/rewind`, `/review`, benchmark runner, privacy, pinned versions ([report](lot1-report.md))
- [x] Lot 2: skill control, checks of the Python written, teaching modes, `/diff`, `/btw`, HTML artifacts, browser ([report](lot2-report.md)); web search not adopted then, added on 2026-12-28 (J-055)
- [x] Lot 3: office skills, own skill-creator, plan mode, review by the agent ([report](lot3-report.md)); student profile dropped

Not verified yet:

- [ ] `guard` with the `powershell` tool on Windows, and the installation on a personal Windows machine (CI installs it on a Windows runner).
- [ ] The online checks ([ci.md](ci.md)): the owner reported a green run after J-044; no result is recorded here for what came after (Lot 3, permissions, hooks, web search).
- [ ] Permission rules tried by hand, and hooks on screen.
- [ ] A web search with a real model, or on Windows and Linux.
- [ ] The features on screen with a real model (see [PROGRESS.md](PROGRESS.md)).

## Sources

- [Pi commands](https://pi.dev/docs/latest/slash-commands)
- [Models](https://pi.dev/docs/latest/models)
- [MCP](https://pi.dev/docs/latest/mcp)
- [Windows](https://pi.dev/docs/latest/windows)
- [Pi packages](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/packages.md)
- [dandjo/pi.dev-extensions](https://github.com/dandjo/pi.dev-extensions)
