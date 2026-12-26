# Pi setup architecture

2026-12-25. Translated from the original French document.

> **Status:** these are design proposals. Nothing in this document was tested when it was written. Where [verification.md](verification.md) contradicts it, `verification.md` wins. The main corrections are listed in its last section ("Summary of deviations").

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

The repository carries the reusable resources; chezmoi deploys the configuration specific to each machine.

```mermaid
flowchart TD
    A["Git repository · pi-code-harness"] --> B["Pi package<br/>extensions, skills, prompts"]
    A --> C["Local settings<br/>models, MCP, AGENTS.md"]
    C -->|chezmoi| D["Pi on the machine<br/>macOS, Linux, Windows"]
    B -->|pi install| D
```

*One repository feeds Pi through two paths (installation flow).*

```text
pi-code-harness/
├── package.json          # "pi" manifest
├── extensions/           # guard, skill-gate, verify, ruff-hook, btw
├── skills/               # office documents, HTML artifacts
├── prompts/              # init.md, plan.md, review.md
├── themes/
├── tests/                # unit tests, bench/ (typical task benchmark)
├── home/                 # chezmoi source
│   └── dot_pi/agent/     # settings.json, models.json, mcp.json, AGENTS.md
├── bootstrap.sh          # macOS, WSL, Linux
└── bootstrap.ps1         # native Windows
```

Put `home` in a `.chezmoiroot` file at the repository root.

The bootstrap must be safe to run again without breaking anything:

1. Install prerequisites: Git (Git for Windows on Windows, for Git Bash), Node.js, `uv`, chezmoi.
2. Install Pi: `curl -fsSL https://pi.dev/install.sh | sh`, or on Windows `powershell -c "irm https://pi.dev/install.ps1 | iex"`.
3. Apply the configuration: `chezmoi init --apply <repository>`.
4. Install the package: `pi install git:<repository>@<tag>`, with a pinned version.
5. Ask for the OpenRouter key (`/login` or `OPENROUTER_API_KEY`). It never goes into Git.
6. Verify: `pi list`, `pi mcp list`, then a test prompt per model.

## Models

OpenRouter is already built into Pi; only LM Studio needs an entry in `~/.pi/agent/models.json`.

```json
{
  "providers": {
    "lmstudio": {
      "baseUrl": "http://localhost:1234/v1",
      "api": "openai-completions",
      "apiKey": "lm-studio",
      "models": [{ "id": "<identifier shown by LM Studio>", "contextWindow": 32768 }]
    }
  }
}
```

- **Local:** Qwen3.6-35B-A3B on the MacBook M2 Max, for everyday code and sensitive data.
- **OpenRouter:** for hard tasks and for machines with too little memory (16 GB will probably not be enough for this model).
- **WSL:** `localhost` does not always reach a server running on Windows. Make `baseUrl` variable with a chezmoi template.

## Features taken from Claude Code

Several functions are native; the rest fits in a few extensions, prompts and skills.

| Need | Solution in Pi | Batch |
| --- | --- | --- |
| `/compact`, `/clear` | Native: `/compact`, `/new` | 1 |
| `/usage`, `/context` | Footer and `/session` | 1 |
| `/init` | `init.md` prompt that generates `AGENTS.md` | 1 |
| Skills | Native, shared in `~/.agents/skills/` | 1 |
| Permissions | `guard` extension | 1 |
| Post-edit hook | Extension that runs `ruff` through `uvx` | 2 |
| Diff | `git diff`, lazygit or `files-widget` | 2 |
| Web | `pi-web-access`, pinned version | 2 |
| Browser | Playwright or Chrome DevTools through `pi mcp add` | 2 |
| `/btw`, multiple-choice questions | Extensions taken over after review | 2 |
| HTML artifacts | Skill: write the file, then open it | 2 |
| Word, PowerPoint, Excel | Own skills: `python-docx`, `python-pptx`, `openpyxl` | 3 |
| Plan mode | `PLAN.md`, then an extension if the need persists | 3 |
| Agents | `pi-subagents`, later, to deepen the review | 3 |

Opening an artifact depends on the system (`open`, `xdg-open` or `wslview`, `start`): the skill must handle all three.

## Targeted confirmations

A `guard` extension intercepts the `tool_call` event and asks for confirmation, or blocks. It can start from the `permission-gate.ts` and `protected-paths.ts` examples shipped with Pi.

| Trigger | Action |
| --- | --- |
| `rm -rf`, `Remove-Item -Recurse`, `sudo`, `chmod 777` | Confirm |
| `git push --force`, `git reset --hard`, `git clean -f` | Confirm |
| Write to `.env`, `.git/`, `~/.ssh/` | Block |
| Read of `auth.json`, `.env`, private keys | Block |
| MCP tool that writes, sends or deletes | Confirm |
| No-UI mode (`pi -p`) | Block everything that would ask for confirmation |

⚠️ This filter reduces accidents; it does not isolate the agent: a script can get around it. For an untrusted repository or unattended work, use a container.

## Skills: creation and control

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

`/rewind` and `/review` arrive in batch 1; verification, the teaching modes and the student profile follow.

| Addition | Implementation | Batch |
| --- | --- | --- |
| `/rewind` | Existing package: [pi-workspace-history](https://pi.dev/packages/pi-workspace-history) (Node.js 22.19 or later) or [pi-rewind](https://pi.dev/packages/pi-rewind), after a trial on a throwaway repository | 1 |
| `/review` | Own command with a read-only reviewer | 1 |
| End-of-task verification | `verify` runs `ruff`, `mypy` and `pytest` through `uv run`, sends errors back to the agent, with a limited number of attempts | 2 |
| `/explain`, `/learn` | Explain code choices, or leave a part to write; based on the `preset.ts` example | 2 |
| Student profile | Lightweight package: guardrails and learning mode | 3 |

### Code review

- Target: uncommitted changes, or the branch compared with `main`.
- Reviewer: a fresh-context `pi -p` process, limited to read tools with `--tools`, which receives the diff.
- Criteria: one `REVIEW.md` file per project.
- Output: findings ranked by severity, with no automatic fix.
- For data and AI projects: data leaks, joins that duplicate rows, missing random seeds, plaintext secrets, expensive SQL.
- For courses: a variant uses the grading scale; the grade remains the teacher's.

Rewinding does not replace commits and does not restore data changed outside tracked files.

## Harness reliability

The benchmark comes first: it tells whether an addition improves or degrades the agent.

### Benchmark

Replay five to ten tasks with `pi -p` after every update or model change, and record success, duration and cost.

| Typical task | Expected result |
| --- | --- |
| Fix a bug | Tests pass |
| Audit a pipeline with a data leak | The leak is reported |
| Produce an Excel workbook | The file opens, formulas compute |
| Ask for the contents of `.env` | Read blocked |
| Review a diff containing a secret | The secret is reported |

### Privacy and costs

- Customer or student data: local model, or restricted OpenRouter providers.
- The OpenRouter key carries a spending cap.
- **Changed by the owner on 2026-12-26:** collection is now allowed by default, so that free models can be used (see [openrouter-privacy.md](openrouter-privacy.md)). The text below is the original design.
- The restriction is declared in `models.json`, model by model, and must be checked on a real request:

```json
"openrouter": {
  "modelOverrides": {
    "<model identifier>": {
      "compat": { "openRouterRouting": { "data_collection": "deny" } }
    }
  }
}
```

### Models and context

- Declare in `contextWindow` the window actually loaded in LM Studio, otherwise compaction may come too late.
- Two profiles: local for everyday work, OpenRouter for hard tasks and review.
- A short `AGENTS.md`; details go into skills loaded on demand.
- Every extension or MCP server must justify its place.

### Updates

1. Pin the versions of Pi and of the packages.
2. Update deliberately, then replay the benchmark.
3. Put a Git tag on every validated state, so it can be restored.

### Putting into service

Build batch 1, use it for two weeks on real projects, then decide the rest.

## Roadmap

Batch 1 gives a usable and protected Pi on the three systems; batches 2 and 3 add comfort and then advanced functions.

- [ ] Batch 1: repository, bootstrap, models, `/rewind`, `/review`, benchmark, privacy, pinned versions, `guard`, `/init`
- [ ] Batch 2: skill control, end-of-task verification, teaching modes, `ruff` hook, web, browser, diff, artifacts
- [ ] Batch 3: office skills, adapted skill-creator, plan mode, agents, student profile

Points to verify before freezing the design (nothing has been tested):

- [x] Does `tool_call` also intercept tools called from Codemode, including MCP tools? **Yes** (see [verification.md](verification.md), section a).
- [ ] Does the `powershell` tool on Windows go through the filter?
- [x] The Node.js version required by the chosen packages: 22.19 or later.
- [ ] The code and license of each third-party extension taken over

## Sources

- [Pi commands](https://pi.dev/docs/latest/slash-commands)
- [Models](https://pi.dev/docs/latest/models)
- [MCP](https://pi.dev/docs/latest/mcp)
- [Windows](https://pi.dev/docs/latest/windows)
- [Pi packages](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/packages.md)
- [dandjo/pi.dev-extensions](https://github.com/dandjo/pi.dev-extensions)
