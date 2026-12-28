# The verify extension

Checks the Python the agent writes, and sends the errors back to it. Ours, in `extensions/verify/`.

## What it does

| When | What runs | Where the errors go |
| --- | --- | --- |
| After each `edit` or `write` of a `.py` or `.pyi` file | `uvx ruff@0.17.8 check --no-fix` on that file | Added to the result of the edit |
| Before the run ends, if a Python file of the project was edited | `uv run ruff check`, `uv run mypy`, `uv run pytest -q` | Back to the agent, which goes on working |

The end checks send failures back **3 times at most** for one request of yours. The fourth failure is written in the session and the run stops. Nothing is fixed automatically.

- **Without a ruff configuration, only errors are reported** (rules `E4`, `E7`, `E9`, `F`), after an edit and at the end. Ruff's own defaults include style advice, and following one of them broke working code in a [measured run](../bench/experiments/2026-12-28-utc-error/record.md). A configuration in the project (`ruff.toml`, `[tool.ruff]`) or your own `~/.config/ruff/ruff.toml` is followed as written.
- The end checks need a `pyproject.toml` in the folder where Pi runs.
- A tool the project does not have is skipped and named in a warning. Add it with `uv add --dev <tool>`.
- `mypy` uses the files your configuration names, or the whole folder when it names none.
- A folder without tests passes.
- In [learn mode](teach.md), the end checks wait while an edited file contains `TODO(you)`.

## Turn it off

Start Pi with `PI_VERIFY=0`:

```bash
PI_VERIFY=0 pi
```

## Limits

- **The end checks run your project's code** (tests, `conftest.py`) without asking, and `guard` does not see these commands. They run only in folders Pi trusts, but Pi trusts a folder with no Pi settings without asking. For a repository you do not trust, set `PI_VERIFY=0` or run Pi in a container.
- `uv run` installs the project's dependencies and can create `.venv` and `uv.lock` in it.
- Files changed through a shell command are not seen.
- The ruff after an edit is pinned here; the one at the end is the project's. Their rules can differ.
- The agent is told not to weaken tests, but nothing prevents it: read the diff (`/review`).
- A check is stopped after 10 minutes and counts as failed.
- Never tried on Windows.

## Tests

`tests/ts/verify.test.ts` covers the decisions with a fake Pi. `tests/integration/verify.py` runs the real Pi on a broken sample project with a fake model and real tools.
