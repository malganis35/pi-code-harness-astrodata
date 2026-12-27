# Lot 2 report (2026-12-27)

Lot 2 is built. Everything was checked on one macOS machine, with Pi 1.12.0. **Nothing was tried by a person, and nothing on Windows or Linux by hand. The first online run failed on Windows, on a mistake in a test (J-044); the owner reported the next run green.**

## What works

| Item | How it was checked |
| --- | --- |
| [Checks of the Python written](verify.md) (2.2) | Real Pi with a broken project; one run with the local model |
| [`/explain`, `/learn`](teach.md) (2.3) | Real Pi; local model |
| [`/skill-gate`](skill-gate.md) (2.1) | Real Pi with a fake scanner; three samples with the real SkillSpector |
| [Browser](web-access.md) (2.4) | Real Pi and server; one local page in Chrome |
| [`/diff`](diff.md), [`/btw`](btw.md), [HTML pages](html-artifact.md) (2.5) | Real Pi; simulated screen; one page opened with the local model |

## Not tested, and why

| Not tested | Why |
| --- | --- |
| Windows, PowerShell, WSL, Linux | No such machine here. `bootstrap.ps1` changed and was not even linted |
| Use on screen by a person | Tests drive Pi by program or in a simulated terminal |
| Opening an HTML page outside macOS | Same |
| Hosted models (OpenRouter) | No credit spent |
| `/btw` while the agent works | Not covered |

## Deviations from the plan

- Order: 2.2, 2.3, 2.1, 2.5, 2.4 (owner).
- No second reading of a skill by a subagent (optional in the plan).
- SkillSpector is not installed by the bootstrap.
- No web search tool: browser only; `pi-web-access` not adopted.
- The bootstrap now only warns when an MCP server is not connected.

## Risks and known limits

- **The skill scan misses plain instructions**: a skill that sends an API key scored 6 of 100.
- **The end checks run the project's code** without asking (`PI_VERIFY=0` turns them off).
- **Web pages can try to steer the agent**; reading tools run without a question.
- `/learn` is a request: the local model ignored it until a reminder was added.
- The browser server depends on alpha versions of Playwright.

## What the owner has to do

1. Run `./bootstrap.sh` again to add the browser server, and install Google Chrome if needed.
2. Install SkillSpector ([skill-gate.md](skill-gate.md#setup)), or every skill stays blocked.
3. Try each feature on screen, on a throwaway project.
4. Read the result of the online checks (GitLab for Linux, the GitHub mirror for macOS and Windows).
5. Decide whether to start Lot 3.
