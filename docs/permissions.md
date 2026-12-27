# Permissions

Your own `allow`, `ask` and `deny` rules on top of the [guard](guard.md), without writing code. Like the guard, they **prevent accidents and are not a sandbox**.

## The two files

| File | For | Read |
| --- | --- | --- |
| `~/.pi/agent/harness.json` | you, everywhere | always |
| `.pi/harness.json` | one project, in the folder Pi is started in | in a trusted folder; it can only tighten: its `allow` entries are ignored |

```json
{
  "permissions": {
    "allow": ["bash(git reset --hard*)"],
    "ask": ["bash(uv add *)"],
    "deny": ["write(data/raw/**)", "bash(dbt run* --target prod*)"]
  }
}
```

The file is JSON. A `hooks` list is accepted and not used yet. Restart Pi, or type `/reload`, after a change. `/permissions` shows the rules in force and the file each comes from.

## Order: the first match wins

1. Built-in block of the guard (secrets, `.git/`, protected paths). No rule lifts it.
2. `deny`, from either file.
3. `ask`, from either file. Without an interface it blocks.
4. `allow`, from your file. It only lifts a confirmation the guard would ask.
5. Built-in confirmation.
6. Otherwise the call runs.

## Writing rules

| Rule | Matches |
| --- | --- |
| `codemode`, `mcp__db__list_*` | a tool by name; `*` stands for anything |
| `bash(pattern)` | a shell command; for `deny` and `ask`, PowerShell too |
| `powershell(pattern)` | a PowerShell command |
| `read(path)`, `write(path)`, `edit(path)`, `grep(path)` | a file; `write` also covers `edit` |

**Commands.** `*` stands for anything, spaces included. `deny` and `ask` apply if any command of the line matches. They look through `sudo`, `env`, `xargs`, `rtk`, `uv run`, `uvx`, `npx`, `python -m`, nested shells and Git's global options, and read `--target=prod` as `--target prod`.

`allow` is narrow on purpose. It applies only if **every** command of the line matches as written, with no redirection, `$( )`, backticks, here-document or script for another shell. A command with `sudo` needs a rule that starts with `sudo`.

**Paths.** Relative to the folder Pi is started in, or absolute, or from `~`. `*` stays in one folder, `**` crosses folders, `dir/**` includes `dir`, and a leading `**/` matches anywhere. Links are followed; upper and lower case are the same. `write` and `read` rules also apply to the files a shell command names (`> file`, `rm`, `cp`, `cat`).

## New and removed rules

The rules are read when the session starts. A new `allow` rule is shown with your first request and applies only if you accept it; `Yes` is preselected, as in every Pi confirmation. Without an interface a new `allow` waits. A `deny` or `ask` rule that disappeared since last time is reported. What you have seen is kept in `~/.pi/agent/harness-accepted.json`.

## A broken file

If a file cannot be understood (bad JSON, unknown key, unknown form of rule), every call that may change something is blocked until you fix it. Reading still works.

## Limits

- ⚠️ **A `deny` on arguments is easy to miss.** `dbt run* --target prod*` does not match `dbt run -t prod`, another order of options, a variable or a script. Deny the whole program, or protect the target itself (database rights), when it matters.
- A shell rule on paths sees the files named on the command line only: not `cd data && rm x`, not a parent folder (`rm -rf data`), not a script.
- The `grep` tool can search a folder that holds a denied file.
- **The agent should not be able to write these files, but nothing can promise it**: a script it runs can change both the rules and the record of what you accepted. The session keeps the rules it read at start.
- A second Pi started by a command of the agent reads the files again.
- The names of MCP tools depend on the server: check them before writing a rule.

## Tests

`tests/ts/guard-permissions.test.ts` covers the order, the matching and the two files. `tests/integration/guard.py` runs the real Pi with a fake model and checks on disk that a refused call changed nothing.
