# Roadmap

The plan for Lots 2 and 3 and the way of working, taken from the original mission. Current state and open questions are in [PROGRESS.md](PROGRESS.md); rules and commands are in [CLAUDE.md](../CLAUDE.md).

Lot 1 is finished ([lot1-report.md](lot1-report.md)). The owner approved Lot 2 on 2026-12-27, in this order: 2.2, 2.3, 2.1, 2.5, 2.4.

After Lot 3, on 2026-12-28: [permission rules](permissions.md), [hooks](hooks.md) (those of a project are not built) and [web search](web-access.md).

## Lot 2 - Quality and comfort

| Step | Build | Verify | State |
| --- | --- | --- | --- |
| 2.1 | `skill-gate`: quarantine in `~/.agents/skills-quarantine/`; the extension itself runs `skillspector scan --format json`; score 0-20 activate, 21-50 confirm, above 50 or incomplete block; hash registry; optional read-only subagent comment that can never lift a block | Fixtures for each band, a scanner failure and a modified approved skill; failure means blocked | Done ([skill-gate.md](skill-gate.md)), without the optional subagent comment |
| 2.2 | `ruff` after edits, and end-of-task `verify` (`ruff`, `mypy`, `pytest` via `uv run`) with a retry limit | Broken sample project: errors reach the agent and the loop stops at the limit | Done ([verify.md](verify.md)); `ruff` after edits removed on 2026-12-29 ([measured](../bench/experiments/2026-12-28-verify-ablation/record.md)) |
| 2.3 | `/explain` and `/learn` teaching modes | Mode switches, persists as documented and can be turned off | Done ([teach.md](teach.md)) |
| 2.4 | Web access and browser (Playwright or Chrome DevTools MCP), pinned; code review and provider restriction of `pi-web-access` before any decision | Servers list correctly; guard rules still apply to their tools | Done: browser; search through DuckDuckGo added on 2026-12-28 ([web-access.md](web-access.md)) |
| 2.5 | Diff view, `/btw`, multiple-choice questions, HTML artifact skill | One test or documented manual check each; artifact opening works on the three systems | Done ([diff.md](diff.md), [btw.md](btw.md), [html-artifact.md](html-artifact.md), [ask-user.md](ask-user.md)); opening tried on macOS only |

For 2.1: SkillSpector exits with 0 for scores up to 50, so the gate must read the score in the JSON output, and require a `SKILL.md` ([verification.md](verification.md)).

End of Lot 2: report, then STOP. Done: [lot2-report.md](lot2-report.md).

## Lot 3 - Advanced

| Step | Build | Verify | State |
| --- | --- | --- | --- |
| 3.1 | Own Word, PowerPoint and Excel skills (`python-docx`, `python-pptx`, `openpyxl`) | Tests generate files, reopen them and check structure and formulas | Done ([office.md](office.md)) |
| 3.2 | Adapted `skill-creator` (`pi -p`, subagents, `uv run`, static report) | A sample skill goes through creation, the gate and activation | Done, own version written from scratch (owner, 2026-12-27), without subagents ([skill-creator.md](skill-creator.md)) |
| 3.3 | Plan mode and a review subagent | Plan mode cannot edit anything except the plan file | Done: plan mode from a third-party package, with limits ([plan-mode.md](plan-mode.md)); own `review_change` tool ([review.md](review.md)) |
| 3.4 | Lightweight student profile: guard rules and learning mode | Clean install contains only the intended resources | Dropped (owner, 2026-12-27) |

End of Lot 3: final report, then STOP. Done: [lot3-report.md](lot3-report.md).

## Way of working

For each step:

1. State the goal and the files to be touched, in three lines at most.
2. Write the tests or checks first, and see them fail where that makes sense.
3. Implement the smallest thing that satisfies them.
4. Run the step's verification and `scripts/check.sh`, and show the real output.
5. Update the docs, [PROGRESS.md](PROGRESS.md) and [JOURNAL.md](../JOURNAL.md), then commit.

If a verification still fails after three attempts, stop and report what failed, what was tried and the options.

A step is done only when its verification and `check.sh` pass, the docs and journal are updated, and it is committed. Each lot report lists what works, what was not tested and why, deviations, risks, and what the owner must do by hand.

## Documentation and quality

- Keep current: `README.md` (what it is, install on each system, first use, uninstall), one page per extension and skill (purpose, settings, limits), troubleshooting, update and rollback procedure, decision records.
- Journal rows are for readers who do not code: no jargon, two short sentences per cell at most.
- Pin tool versions, CI actions and images. The coverage floor only goes up.
- CI uses no model and no secret. The model benchmark is run by hand and its dated results are committed.

## At the end of the project

The owner removes the OpenRouter key from the keychain.
