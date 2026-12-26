---
description: Write or update the project instructions (AGENTS.md) from what is in the repository
argument-hint: "[focus]"
---
Write the instructions file that future agent sessions will read in this project. Focus: ${@:-the whole project}.

1. Look before writing: README, package and build manifests, CI configuration, the top-level folders, and any existing AGENTS.md, AGENTS.override.md or CLAUDE.md. Do not open secrets (.env files, keys).
2. Existing instructions come first:
   - If AGENTS.md exists, update it. Keep the rules people wrote; list any that look outdated instead of removing them.
   - If there is a CLAUDE.md and no AGENTS.md, do not create AGENTS.md: it would be read instead of CLAUDE.md and hide it. Say so, propose additions to CLAUDE.md, and change it only if I ask.
   - AGENTS.override.md is read instead of the two others: tell me if it exists.
3. Write at most 40 lines: a `# <name>` title, then these headings, spelled exactly:
   - ## Project: what it is, in two sentences.
   - ## Commands: install, run, test, lint. Copy them from a file (README, scripts, CI, Makefile). If no file writes one down, you may give the usual command for a declared tool, followed by "(not verified)".
   - ## Layout: the folders that matter and what each holds.
   - ## Conventions: what the code and the configuration show.
   - ## Do not: things that would break or leak something here.
4. Write only what you checked. Leave a section out rather than guess.
5. Tell me in a few lines what you wrote and what you could not find.
