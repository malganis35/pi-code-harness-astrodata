# /rewind

`/rewind` brings the files of a Git repository back to an earlier point of the session. It comes from the third-party package [`pi-rewind`](https://github.com/arpagon/pi-rewind) (MIT), pinned to 0.5.1; both bootstraps install it. **It is not a backup and does not replace commits.**

## Use

Type `/rewind`, choose a point ("Session start", or a turn), choose "Files only", "Conversation only" or both, then confirm the preview. A rewind can be undone from the same menu.

## Limits

- **Starting a session deletes the checkpoints of earlier sessions in the same repository**, including those of another Pi still running there, and of a `pi -p` run.
- Git repositories only. Nothing outside the repository is restored (databases, other folders, cloud).
- The branch tip does not move: a commit made by the assistant stays. Rewinding is refused on another branch.
- Not saved, so not restored: ignored files; untracked files under `node_modules`, `venv`, `.venv`, `env`, `.env`, `dist`, `build` and cache folders; untracked files over 10 MiB; untracked folders with 200 files or more.
- A point is recorded after a turn that used `write`, `edit` or `bash`, not one that only used PowerShell or MCP tools.
- Untracked files that Git does not ignore are copied into `.git` (`refs/pi-checkpoints/*`), **including secrets** such as `.env.local`. `git push --mirror` would publish them. Ignore your secret files.
- Use the `/rewind` command: the package also declares an Esc Esc shortcut, which has not been tried.

## Remove

`pi remove npm:pi-rewind` uninstalls it. `git for-each-ref refs/pi-checkpoints` lists what it left in a repository; `git update-ref -d <ref>` removes one.

## Tests

`tests/integration/rewind.py` runs the real Pi with a fake model on a throwaway repository: it changes, deletes and creates files, rewinds, and compares checksums. It runs in CI on Linux, macOS and Windows ([ci.md](ci.md)); never tried on screen.
