# Plan mode

`/plan` makes the model explore and write a plan before it edits anything, much like plan mode in Claude Code. It comes from the third-party package [`@narumitw/pi-plan-mode`](https://github.com/narumiruna/pi-extensions/tree/main/packages/pi-plan-mode) (MIT), pinned to 0.68.0; both bootstraps install it.

⚠️ **It helps you plan; it does not protect your files.** It is not a sandbox (see [Limits](#limits)). Keep `guard`, and commit before a task that matters.

## Use

| To | Do |
| --- | --- |
| start planning | `/plan start`, then `Enter` twice (the first one completes the command) |
| start Pi already planning | `PI_PLAN_MODE=1 pi` (PowerShell: `$env:PI_PLAN_MODE = "1"; pi`) |
| review the plan | when the model submits it, a menu opens |
| run it | `Implement here` (same conversation) or `Start fresh and implement` |
| change it | `Stay in Plan mode`, then type your remarks |
| keep it for later | `Save for later`; `Export plan…` writes it to a file |
| leave without running | `/plan exit` |

While planning, `edit` and `write` are refused except on one draft file under `~/.pi/agent/pi-plan-mode/drafts/`, and the shell only runs commands the package judges to be inspection. The model can ask questions through the package's own `plan_mode_question` tool. Settings are in `/plan settings`.

## Limits

- ⚠️ **Do not type while the review menu is open.** The text is ignored and `Enter` picks the highlighted entry, at first `Implement here`. Choose `Stay in Plan mode` before typing.
- **The shell filter can be passed.** `sort -ro data.txt other.txt` overwrites a file. Test and check commands (`npm test`, `pytest`, `cargo test` and others) are allowed on purpose and run the project's own code.
- `ask_user_question` ([ask-user.md](ask-user.md)) is refused while planning. Adding it to `defaultPlanTools` in `~/.pi/agent/pi-plan-mode.json` allows it, but then there is no draft file.
- A command behind the `rtk` prefix is refused.
- Other tools (extensions, MCP, `codemode`) are refused unless you select them with `/plan tools` before starting.
- No progress tracking while the plan is carried out.
- The model sees two more tools (`plan_mode_question`, `plan_mode_complete`) even outside plan mode.
- Its dependency `@narumitw/pi-tui-kit` is not pinned (see [THIRD_PARTY.md](../THIRD_PARTY.md)).
- A real model and Windows have not been tried.

## Remove

`pi remove npm:@narumitw/pi-plan-mode`, and delete the line that installs it in the bootstraps.

## Tests

`tests/integration/plan_mode.py` runs the real Pi with a fake model: nothing changes while planning, without an interface the plan is never approved, `Stay in Plan mode` keeps the project read-only and `Implement here` lets the model write. It goes through RPC dialogs, not the terminal screen, and does not test the ways around the filter. Run on macOS only.
