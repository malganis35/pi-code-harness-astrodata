## v0.1.1 (2026-12-28)

Privacy fix for OpenRouter. In `0.1.0`, a mistake anywhere in `models.json` made Pi ignore the file, and requests left with no restriction on data collection. Now nothing is sent to OpenRouter until the file is fixed.

`"deny"` now also applies when nothing is configured, including an installation of the package alone: free models may stop answering there. The new `/privacy` command shows what is in force.

### Fix

- **privacy**: send nothing to OpenRouter when models.json is rejected [J-065]

## v0.1.0 (2026-12-28)

First numbered release: a pinned Pi, safety confirmations and permission rules, hooks, planning, review, teaching modes, office skills, a browser and web search.

The list below is the whole history, so an older line can be undone by a newer one. In particular, OpenRouter **data collection is refused by default**; allowing it is your choice.

An existing installation keeps its previous settings. To refuse collection on it, run the bootstrap once with `PI_OPENROUTER_DATA_COLLECTION=deny`.

### Feat

- **privacy**: refuse OpenRouter data collection by default, allow it on request [J-058]
- **web**: add web search through the DuckDuckGo MCP server [J-055]
- **hooks**: run the user's commands on agent events [J-054]
- **guard**: configurable permission rules and /permissions [J-053]
- **guard**: close the harness folder to writes unless started to work on it [J-052]
- **review**: let the agent ask the read-only reviewer [J-048]
- **skill-creator**: create, check and try a skill from the quarantine [J-046]
- **office**: add own Word, PowerPoint and Excel skills [J-045]
- **web**: add the Playwright browser server and close Lot 2 [J-042]
- add /diff, /btw and an HTML page skill [J-040]
- **skill-gate**: scan a skill before Pi can load it [J-039]
- **teach**: add the /explain and /learn teaching modes [J-038]
- **verify**: check the Python the agent writes and send errors back [J-037]
- **plan-mode**: let the model plan before it edits [J-035]
- **models**: add an optional LM Studio server on another machine [J-030]
- **ask-user**: let the model ask multiple-choice questions [J-028]
- **free-models**: offer the free OpenRouter models that answer [J-024]
- **models**: allow OpenRouter data collection by default [J-022]
- **bench**: add an eight-task benchmark with a tested runner [J-016]
- **review**: add /review with a separate read-only reviewer [J-015]
- **rewind**: install pi-rewind 0.5.1 for /rewind [J-014]
- **prompts**: add /init and short global instructions [J-011]
- **guard**: confirm discarding git changes and truncate [J-010]
- **guard**: confirm or block risky tool calls [J-009]
- **models**: configure providers and restrict OpenRouter data collection [J-006]
- **bootstrap**: install a pinned Pi and a create-only configuration [J-005]
- **secrets**: add keychain wrapper for the OpenRouter key [J-003]

### Fix

- **privacy**: make the live benchmark refuse collection by default [J-059]
- **guard**: close the bypasses found before configurable permissions [J-051]
- **skill-creator**: accept more triggers, start trials from a folder, ask for tested scripts [J-047]
- **guard**: judge commands behind the rtk prefix [J-031]
- **ci**: make the checks pass on GitHub's Windows runner [J-025]
- **prompts**: make /init read only and save its file [J-012]
