# /review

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

`tests/ts/review.test.ts` covers what is collected and how the reviewer is started. `tests/integration/review.py` runs the real Pi with a fake model that tries to write. It runs in CI on Linux, macOS and Windows ([ci.md](ci.md)); never tried on screen.
