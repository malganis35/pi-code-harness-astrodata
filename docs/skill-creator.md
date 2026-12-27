# The skill-creator skill

Ask the agent to create, change or test a skill. Ours, in `skills/skill-creator/`, written for Pi.

```text
Create a skill named release-notes that writes short release notes from the git log.
```

| Step | Who | How |
| --- | --- | --- |
| Create, only in `~/.agents/skills-quarantine/` | agent | `creator.py new` |
| Check its form | agent | `creator.py check` |
| Scan and activate | **you** | [`/skill-gate <name>`](skill-gate.md), then `/reload` |
| Try it on two or three real requests | agent | `creator.py try` |
| Read the report in `artifacts/` | you | |

**The check** refuses what Pi would not load or what cannot work: header, name, description over 1,024 characters, an unquoted `:`, a named file that is missing, a leftover TODO, a link. It warns about a long description, a long body, and no "Use when". It says nothing about quality.

**The trial** runs each case twice with `pi -p`, with the skill and without any skill, each in a new folder: empty, or a copy of the folder the case names in `from` (inside the project, without secrets or links). A case passes when the answer holds the expected texts and the expected files were created or changed. It refuses a skill that `/skill-gate` has not approved, and Pi's gate refuses one changed since.

## Limits

- **A trial costs two model runs per case**, and runs the model with its tools without a screen. [`guard`](guard.md) then blocks what it would confirm; it is not a sandbox.
- Expected texts and files are a crude test: read the outputs in the report. One run each is too few to measure a small difference.
- Only the existence and change of files are checked, not their content: open them or read the report.
- The command that runs `pi` is the one on `PATH`, or `SKILL_CREATOR_PI`.
- With the local model on macOS, creation and check worked in one try (the skill it wrote had a small typo in a command). The gate and the trial were not run with a real model. Never tried on Windows or Linux by hand.

## Compared with Anthropic's skill-creator (2026-12-27)

Four simple tasks, two cases each, one run per case, all run by the local model: skills written with this skill-creator passed 55 checks of 55, skills written by Claude with its own 55 of 55, the local model without a creator 54 of 55, and no skill 4 of 55 (the requirements were only in the skills). The tasks were too easy to separate the writers. On a harder CSV file chosen afterwards, Claude's script was right and the local model's gave a wrong report without an error: that is why the guide now asks for a hard input.

Written from scratch: nothing is copied from another skill-creator. Unlike Anthropic's, it has no grading or comparison by subagents (Pi has none built in) and does not tune descriptions automatically.

Tests: `tests/python/test_skill_creator.py`, `tests/integration/skill_creator.py` (real Pi, fake model and scanner).
