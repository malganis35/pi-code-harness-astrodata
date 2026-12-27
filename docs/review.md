# Review by a second agent

`/review` asks a second Pi to review your change. It did not write the code, it can only read, and it fixes nothing. **It is an aid, not a guarantee:** read the change yourself.

## Use

- `/review` reviews what is not committed: changed, staged and new files.
- `/review main` reviews everything since your branch left `main`, committed or not.

Add a `REVIEW.md` at the root of the folder where you run Pi to say what matters in this project, for example:

```markdown
# Review criteria
- Each order appears once in revenue figures.
- Customer emails never leave our systems.
```

The report is added to the conversation, so you can then ask "fix 1". With `pi -p "/review"` it is printed on the error output.

The review uses the model and thinking level of your session. To review with a stronger model, pick it with `/model` first.

## When the agent asks for it

The agent can start the same review itself, with its `review_change` tool: ask "review my change before I commit". It reads the report and tells you what was found.

- At most **two reviews per request** of yours; each one is a model run, paid if your model is.
- The tool's instructions also ask the agent to review after changing several files. **Do not count on it:** in one try (2026-12-27, local model) it reviewed when asked, and did not after changing two files by itself.
- The report enters the conversation as a tool result. It comes from a model that read an untrusted diff: read the changes the agent makes afterwards.
- In [plan mode](plan-mode.md) the tool is refused unless you select it with `/plan tools`.
- To turn it off: `pi --exclude-tools review_change`.

Why not Pi's example subagent extension: it starts general agents with any tool, from definition files. Reusing `/review` keeps one read-only reviewer to check.

## What the reviewer can do

- Tools: `read`, `grep`, `find`, `ls`. No shell, no write, no edit, no MCP.
- A new process: no conversation history, no `AGENTS.md`, no project settings, no other extension. `guard` and the OpenRouter restriction stay on.

## Limits

- **The diff is sent to the model provider**, including any key written in the code (finding it is the point). Changed secret files (`.env`, keys) are only named. Use a local model for sensitive code.
- The diff is untrusted text: a comment in it can try to steer the reviewer. `REVIEW.md` is read from your working files, so the change under review can also edit it.
- The reviewer can read files outside the project that are not recognised as secrets, and `grep` over a folder can show lines of a secret file that Git does not ignore.
- A change over 150,000 characters is cut; a very large or binary new file is only named.
- The reviewer stops after 15 minutes.

## Tests

`tests/ts/review.test.ts` covers what is collected and how the reviewer is started. `tests/integration/review.py` runs the real Pi with a fake model that tries to write, by command and by the tool. It runs in CI on Linux, macOS and Windows ([ci.md](ci.md)); never tried on screen.
