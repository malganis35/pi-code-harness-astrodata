# Hooks

Run your own commands on agent events, without writing code: lint a file after an edit, check the project before a run ends, get a notification when Pi waits for you.

⚠️ **Hooks are not checked by the [guard](guard.md).** A hook runs its command with your rights. That is why a hook runs only once you have seen and accepted it.

## Write one

In `~/.pi/agent/harness.json`, the file that also holds your [permission rules](permissions.md):

```json
{
  "hooks": [
    { "event": "after_edit", "match": "**/*.sql",
      "command": ["uv", "run", "sqlfluff", "lint", "{file}"] },
    { "event": "before_settle", "match": "models/**",
      "command": ["uv", "run", "dbt", "parse"], "timeout": 300 },
    { "event": "needs_attention",
      "command": ["osascript", "-e", "display notification \"Pi is waiting\""] }
  ]
}
```

Restart Pi or type `/reload`, then send a request: Pi shows the new hooks and asks. `/hooks` lists them and says which are on.

| Event | When it runs | When it fails |
| --- | --- | --- |
| `session_start` | A session starts | You are warned |
| `after_edit` | After `write` or `edit` on a matching file | The output is added to what the model reads |
| `before_settle` | Before the run ends, if a matching file was changed | The output goes back to the model, 3 times at most |
| `needs_attention` | A question is shown to you, or a run ends (not after `Escape`) | Nothing |

| Key | Meaning |
| --- | --- |
| `command` | The program and its arguments, as a list. No shell: no pipe, no `>`, no `$VARIABLE` |
| `{file}` | The changed file, in `after_edit` only, as one whole argument |
| `match` | A path pattern, as in [permission rules](permissions.md#writing-rules). All files without it |
| `timeout` | Seconds, 60 by default |

Long output is cut to its last 4,000 characters.

## When a hook does not run

- A new or changed hook you have not accepted. Without an interface (`pi -p`) nothing new is accepted.
- `before_settle` also asks **once per session** before its first run, because it runs your project's code, which the agent may just have written. Without an interface it does not run.
- In a folder Pi does not trust, only `needs_attention` runs. Pi trusts a folder with no Pi settings without asking.
- The hooks of a project's `.pi/harness.json` are **not run** in this version.
- `PI_HOOKS=0 pi` turns all hooks off.

A hook that cannot be understood makes the whole file invalid, and the guard then [blocks every change](permissions.md#a-broken-file).

## Limits

- Accepting a hook accepts its command, not the code that command runs: a macro, a configuration file or a script of the project can change later.
- Files changed by a shell command are not seen by `after_edit` and `before_settle`.
- A hook that times out is stopped, but a program it started may keep running.
- What you accepted is kept in `~/.pi/agent/harness-hooks.json`. A script run by the agent could change it, as it could change the hooks.

## Tests

`tests/ts/hooks.test.ts` covers each event, the limits and the refusals. `tests/integration/hooks.py` runs the real Pi with a fake model and checks which hooks ran.
