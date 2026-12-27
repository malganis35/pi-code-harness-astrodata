# The skill-gate extension

A skill is instructions, and sometimes scripts, that the model follows. `/skill-gate` has [SkillSpector](https://github.com/NVIDIA/SkillSpector) scan it before Pi can load it. Ours, in `extensions/skill-gate/`. **It lowers a risk; it does not prove a skill is safe. Read a skill before you use it.**

## Setup

SkillSpector is not installed by the bootstrap. Install the tested version once (about 170 MB):

```bash
uv tool install --python 3.13 git+https://github.com/NVIDIA/skillspector.git@507556b02a3025923859f9e6bc3b539d46ef8c4e
```

That is v2.14.0. `PI_SKILLSPECTOR` names another path to it. Without the scanner, every skill is blocked.

## Use

1. Put the skill's folder, with its `SKILL.md`, in `~/.agents/skills-quarantine/<name>/`. Pi does not load this folder.
2. Run `/skill-gate <name>`, then `/reload`.

| Scan result | What happens |
| --- | --- |
| Score 0 to 20 | Moved to `~/.agents/skills/<name>/` |
| Score 21 to 50 | You are asked; without an interface it is refused |
| Score above 50 | Blocked, with no question |
| A critical finding, a scanner that fails or is missing, a report that is unreadable or incomplete, a folder with a link | Blocked, with no question |

`/skill-gate` alone lists what waits, what is blocked and what was never checked. The findings of the scan are shown with the result.

To write a skill, see [skill-creator.md](skill-creator.md).

## After approval

The fingerprint of each approved folder is kept in `~/.agents/skill-gate.json`. When a file of an approved skill changes, the skill is blocked: it is not offered to the model, `/skill:<name>` does nothing and reading its files is refused. `/skill-gate <name>` scans it again. If the register cannot be read, every installed skill is blocked.

At startup, skills that are blocked or were never checked are named. A skill you installed yourself is reported and still works until a scan refuses it.

The model cannot write into `~/.agents/skills`, `~/.pi/agent/skills` or the register with its write and edit tools.

## Limits

- **The scan is static and weak against plain instructions.** In a test, a skill telling the model to send an API key to a web address scored 6 of 100 and would be activated without a question. Its findings are shown: read them, and the skill.
- A shell command can still copy a skill into place or change the register. This is not a sandbox.
- Not checked: skills of a project (`.agents/skills`, `.pi/skills`), of installed packages, of the `skills` setting and of `--skill`, and single `.md` files placed directly in a skills folder.
- Extensions are code, not skills: review them yourself.
- SkillSpector's model-assisted mode is not used: with the local model tried, it could not read the answers. Nothing leaves the machine.
- The optional second reading by a read-only subagent is not built.
- Never tried on screen or on Windows.

## Tests

`tests/ts/skill-gate.test.ts` covers each score band and each failure with a fake scanner. `tests/integration/skill_gate.py` runs the real Pi with a fake scanner and reads what the model is told. By hand, with the real scanner: `PI_SKILLSPECTOR=<path> uv run python tests/live/skill_gate.py`.
