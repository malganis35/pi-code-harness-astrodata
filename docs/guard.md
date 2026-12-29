# The guard extension

Confirms or blocks risky tool calls made by the model. **It prevents accidents. It is not a sandbox:** it reads the text of a call, and a script or an obfuscated command gets past it. For an untrusted repository or unattended work, run Pi in a container (Pi's `docs/containerization.md`).

## What it does

| Call | Action |
| --- | --- |
| Recursive or forced deletion (`rm -r`, `rm -f`, `Remove-Item -Recurse` or `-Force`, `rmdir /s`, `del /s`, `find -delete`) | Confirm |
| `sudo`, `doas`, `Start-Process -Verb RunAs`, `chmod 777` | Confirm |
| `git push --force` (also `-f`, `--force-with-lease`, `+branch`) or deleting on the remote (`--delete`, `-d`, `:branch`, `--mirror`, `--prune`), `git reset --hard`, `git clean -f` | Confirm |
| `git checkout -- <paths>`, `git checkout .`, `git restore` (not `--staged` alone), `checkout -f`, `switch -f` or `--discard-changes` | Confirm |
| `git branch -D` (or `-d` with `--force`), `truncate` | Confirm |
| MCP tool, unless its server declares it read-only and not destructive | Confirm |
| Read of a secret: `.env`, `.env.*`, `auth.json`, `mcp-auth.json`, private keys (`id_rsa`, `*.pem`, `*.key`, `*.p12`, `*.pfx`), anything in `~/.ssh` except `*.pub` | Block |
| Write to a secret, to `.git/` or to `~/.ssh/` | Block |
| Write to Pi's folders (`~/.pi/`, and the agent folder if moved), except the [plan mode](plan-mode.md) drafts | Block |
| Write to the folder the harness is loaded from (your clone), unless Pi was started with `PI_HARNESS_DEV=1` | Block |
| Write to a `.pi/harness.json` ([permission rules](permissions.md)) | Block |
| Write to a shell startup file in your home folder (`.zshrc`, `.bashrc`, `.profile` and the like, fish configuration, PowerShell profiles) | Block |

`.env.example`, `.env.sample`, `.env.template` and `.env.dist` are not secrets.

The guard reads through the programs that run another command (`env`, `xargs`, `nice`, `timeout`, `stdbuf`, `setsid`, `sudo`, `uv run`, `uvx`, `npx`, `python -m`, and their options) and judges the command given to `find -exec`, with the names searched for.

A confirmation shows the whole command. Above 2,000 characters it shows both ends, and says how many characters are left out.

A command behind the [RTK](https://github.com/rtk-ai/rtk) prefix is judged like the command itself: `rtk git push --force`, `rtk proxy rm -rf x`, `rtk read .env`. This covers commands the model writes that way. An extension that rewrites commands must load after the guard, so that the guard sees what the model asked for. The harness's own rewrite (`PI_HARNESS_RTK=1`) does; the extension written by `rtk init --agent pi` does not, because Pi loads the extensions of the agent folder before those of packages. What `rtk` then runs is up to `rtk`: the guard does not judge the rewritten command.

**Without an interface** (`pi -p`, JSON mode) everything that would be confirmed is blocked.

It applies to the built-in tools, PowerShell, tools called from Codemode and MCP tools. Your own rules go in [permissions.md](permissions.md). The commands of your [hooks](hooks.md) are not checked by the guard. To do a blocked action yourself, type it with `!` in Pi, or run it in your own terminal.

## Working on the harness

The agent cannot change the folder the harness is loaded from, so it cannot rewrite its own safety rules. To develop the harness with Pi, start it with the variable set:

```sh
PI_HARNESS_DEV=1 pi
```

In PowerShell: `$env:PI_HARNESS_DEV = "1"; pi`, then `Remove-Item Env:PI_HARNESS_DEV`. It opens that folder only: `~/.pi/`, `.git/`, secrets and startup files stay protected. It is read when Pi starts, so a command of the agent cannot change it for the running session. A command that starts a second Pi with the variable is not detected.

## Limits

Not detected:

- `find -exec` without `-name` or `-path`, a `{}` inside a quoted command line, or names passed to `xargs` through a pipe (`find . -name .env | xargs cat`).
- Indirection: a script file, `python -c` or any interpreter code, a variable (`f=.env; cat $f`), an encoded string.
- Other destructive commands: `git checkout <file>` without `--`, `git stash drop`, `git config`, `Clear-Content`, `>` over an ordinary file, database or cloud commands.
- A search over a whole folder (`grep`, `rg`) can show lines of a secret file that Git does not ignore.
- Tools added by other extensions.
- Commands you type yourself with `!`.

Other limits:

- `pi -ne`, a load error or removing the package switches the guard off.
- MCP hints are declared by the server and are not verified.
- A certificate in a `.pem` file is blocked like a key.
- PowerShell commands and Windows paths are tested as text only. The tests run on a Windows runner, but `guard` has never been tried with the real `powershell` tool.

## Tests

`tests/ts/guard-rules.test.ts` is a table of commands and expected decisions, including ways around the rules and harmless commands. `tests/integration/guard.py` runs the real Pi with a fake model and checks what actually happened on disk.
