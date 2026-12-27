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

**The trial** runs each case twice with `pi -p`, with the skill and without any skill, each in an empty folder. A case passes when the answer holds the expected texts and the expected files exist. It refuses a skill that `/skill-gate` has not approved, and Pi's gate refuses one changed since.

## Limits

- **A trial costs two model runs per case**, and runs the model with its tools without a screen. [`guard`](guard.md) then blocks what it would confirm; it is not a sandbox.
- Expected texts and files are a crude test: read the outputs in the report. One run each is too few to measure a small difference.
- An empty folder: a skill that needs a project (a Git history, data files) cannot be tried this way yet.
- The command that runs `pi` is the one on `PATH`, or `SKILL_CREATOR_PI`.
- With the local model on macOS, creation and check worked in one try (the skill it wrote had a small typo in a command). The gate and the trial were not run with a real model. Never tried on Windows or Linux by hand.

Written from scratch: nothing is copied from another skill-creator. Unlike Anthropic's, it has no grading or comparison by subagents (Pi has none built in) and does not tune descriptions automatically.

Tests: `tests/python/test_skill_creator.py`, `tests/integration/skill_creator.py` (real Pi, fake model and scanner).
