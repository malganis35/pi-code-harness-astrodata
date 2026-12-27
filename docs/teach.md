# Teaching modes

`/explain` and `/learn`. Ours, in `extensions/teach/`.

| Command | What the agent does |
| --- | --- |
| `/explain` | Does the task, then explains its choices: why this approach, which alternative it set aside, which concept is behind it |
| `/learn` | Writes everything but one small, meaningful part, marked `TODO(you)`, asks you to write it, then reviews your code |

- Run the same command again to turn the mode off, or use `/explain off`, `/learn off`.
- One mode at a time: turning one on turns the other off.
- The footer shows the mode.
- The mode belongs to the session: it stays after `/reload` and when you resume the session. A new session has none.
- In `/learn` mode, the [end checks](verify.md) wait while a Python file the agent edited still contains `TODO(you)`, so that failing tests do not push the agent to write your part. They run again after your next request once the marker is gone and the agent has worked.

## Limits

- **These are instructions, not a barrier.** The model can ignore them and write the whole solution. Read what it wrote.
- With `qwen/qwen3.6-35b-a3b`, the system prompt alone was ignored in 2 tries of 2 when the request said "make the test pass". With a short reminder added next to each request, the part was left open in 1 try of 1. Other models were not tried.
- The hint the agent gives can reveal most of the answer. Ask for less if you want to search.
- Never tried on screen or on Windows.

## Tests

`tests/ts/teach.test.ts` covers the commands with a fake Pi. `tests/integration/teach.py` runs the real Pi with a fake model and reads what it is sent: on, off, resumed and new sessions.
