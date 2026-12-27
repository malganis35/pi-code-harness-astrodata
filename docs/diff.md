# /diff

Shows the current change in the session. Ours, in `extensions/diff/`.

```text
/diff          changes since the last commit, new files included
/diff main     changes since the point where the branch left main
```

- **The model does not see it**: nothing is added to the conversation and nothing is sent.
- Secret files (the list of [`guard`](guard.md)) are named, never shown. The content of other files is not searched for keys.
- Long changes are folded after 40 lines and cut after 150,000 characters.
- The change is saved in the session file.
- It reads Git: it needs a repository. It does not change anything.

Tried on a simulated screen on macOS, not on a real one nor on Windows. Tests: `tests/ts/comfort.test.ts`, `tests/integration/comfort.py`.
