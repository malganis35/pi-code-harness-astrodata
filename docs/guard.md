# The guard extension

Confirms or blocks risky tool calls made by the model. **It prevents accidents. It is not a sandbox:** it reads the text of a call, and a script or an obfuscated command gets past it. For an untrusted repository or unattended work, run Pi in a container (Pi's `docs/containerization.md`).

## What it does

| Call | Action |
| --- | --- |
| Recursive or forced deletion (`rm -r`, `rm -f`, `Remove-Item -Recurse` or `-Force`, `rmdir /s`, `del /s`, `find -delete`) | Confirm |
| `sudo`, `doas`, `Start-Process -Verb RunAs`, `chmod 777` | Confirm |
| `git push --force` (also `-f`, `--force-with-lease`, `+branch`), `git reset --hard`, `git clean -f` | Confirm |
| `git checkout -- <paths>`, `git checkout .`, `git restore` (not `--staged` alone), `checkout -f`, `switch -f` or `--discard-changes` | Confirm |
| `git branch -D` (or `-d` with `--force`), `truncate` | Confirm |
| MCP tool, unless its server declares it read-only and not destructive | Confirm |
| Read of a secret: `.env`, `.env.*`, `auth.json`, `mcp-auth.json`, private keys (`id_rsa`, `*.pem`, `*.key`, `*.p12`, `*.pfx`), anything in `~/.ssh` except `*.pub` | Block |
| Write to a secret, to `.git/` or to `~/.ssh/` | Block |

`.env.example`, `.env.sample`, `.env.template` and `.env.dist` are not secrets.

A command behind the [RTK](https://github.com/rtk-ai/rtk) prefix is judged like the command itself: `rtk git push --force`, `rtk proxy rm -rf x`, `rtk read .env`. This covers commands the model writes that way. An extension that rewrites commands must still load after the guard, so that the guard sees what the model asked for.

**Without an interface** (`pi -p`, JSON mode) everything that would be confirmed is blocked.

It applies to the built-in tools, PowerShell, tools called from Codemode and MCP tools. There is no setting and no allow list. To do a blocked action yourself, type it with `!` in Pi, or run it in your own terminal.

## Limits

Not detected:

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
