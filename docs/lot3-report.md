# Lot 3 report (2026-12-27)

Lot 3 is closed: three steps built, the student profile dropped by the owner. Everything was checked on one macOS machine, with Pi 1.12.0. **Nothing built in this lot was tried on screen by a person, on Windows or Linux, or by the online checks (not pushed yet when this was written).**

## What works

| Item | How it was checked |
| --- | --- |
| [Word, PowerPoint and Excel skills](office.md) (3.1) | Files built, reopened and checked; real Pi; one workbook made with the local model |
| [Own skill-creator](skill-creator.md) (3.2) | Real Pi: creation, gate, activation and trial; one skill written with the local model; four-task comparison with Anthropic's |
| [Plan mode](plan-mode.md) (3.3) | Third-party package; real Pi with a fake model |
| [`review_change`](review.md) (3.3) | Real Pi with a fake model; one try with the local model |

## Not tested, and why

| Not tested | Why |
| --- | --- |
| Windows, PowerShell, WSL, Linux | No such machine here |
| Use on screen by a person | Tests drive Pi by program |
| Opening the Office files in Word, PowerPoint or Excel | Files were reopened by program only; formulas are not computed |
| Hosted models (OpenRouter) | No credit spent |
| The new advice of the skill-creator (scripts, hard input) | Not tried again with a model |

## Deviations from the plan

- Student profile (3.4) not built (owner, 2026-12-27).
- The skill-creator is written from scratch, not adapted, and uses no subagents.
- No general subagents: `review_change` reuses the read-only reviewer of `/review`, not Pi's example extension.
- Plan mode comes from a third-party package.

## Risks and known limits

- **Plan mode is not a sandbox**: its shell filter can be passed.
- **The agent does not ask for a review by itself** (one local try); ask for it.
- A review report is advice from a model that read an untrusted diff.
- A skill-creator trial checks that files were created or changed, not their content, and costs two model runs per case.
- The comparison of skill writers is small: four easy tasks, one run per case, one model.

## What the owner has to do

1. Approve the push, then read the online checks (GitLab, and the GitHub mirror for macOS and Windows).
2. Restart Pi, then try on screen: an Office file, a skill through `/skill-gate`, plan mode, a review asked in plain words.
3. Open one generated Office file in the real application.
4. Run the benchmark with a real model ([benchmark.md](benchmark.md)): never done.
