---
name: skill-creator
description: Create or improve a Pi skill, check it and measure whether it helps. Use when the user wants to make, change, test or review a skill.
---

# Skill creator

`<skill folder>` is the absolute folder of this SKILL.md file. A skill the gate has not approved
is never run: the order below matters.

1. Agree with the user on one task: what triggers it, what a good result looks like, and what
   it must not do. Do not write a skill for something you already do well.
2. `uv run <skill folder>/creator.py new <name> "<what it does>. Use when <situation>."`
3. Edit the SKILL.md it wrote, in `~/.agents/skills-quarantine/<name>/`. Keep it short: steps,
   commands, checks, limits. Put long material in `references/`, repeated code in `scripts/`
   (Python run with `uv run`, versions pinned). No key, password or personal data.
   **Anything counted, computed or parsed goes into a script**: by hand, a model gets it wrong.
   Name it `<skill folder>/scripts/<file>`, and run it yourself on a hard input before going on
   (empty input, accents, a semicolon or a line break inside data, a missing value). It must
   give the right answer or fail with a message, never a wrong answer in silence.
4. `uv run <skill folder>/creator.py check ~/.agents/skills-quarantine/<name>` until no error.
5. Ask the user to run `/skill-gate <name>`, then `/reload`. You cannot do it for them. Stop and
   wait.
6. Write `skill-cases.json` in the project: two or three real requests, each with what proves
   success.

```json
[{"prompt": "a real request", "from": "skill-fixtures/case1",
  "expect": ["a text the answer must hold"], "files": ["out.txt"]}]
```

`from` is optional: a folder of the project, copied for each run (a data file, a Git repository
you prepared). It may hold no secret and no link. A file of `files` counts only if the run
creates or changes it.

7. Tell the user that a trial costs two model runs per case, then run
   `uv run <skill folder>/creator.py try <name> skill-cases.json`. Each run starts in an new
   folder, without a screen: what needs a confirmation is refused.
8. Read the report in `artifacts/`. If the runs without the skill pass as often as those with
   it, say so: the skill may be useless, or the cases too easy.

To change an approved skill, copy its folder to `~/.agents/skills-quarantine/<name>/`, edit the
copy, and go again from step 4.
