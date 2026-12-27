# /btw

A side question that does not go into the conversation. Ours, in `extensions/btw/`.

```text
/btw why did we choose polars here?
```

- The current model reads the conversation and answers. It has no tools and changes nothing.
- The question and the answer are shown and saved in the session, and the model never sees them again.
- **It costs a request**: the conversation (its last 100,000 characters) is sent again, to the same provider as usual. Your OpenRouter setting ([openrouter-privacy.md](openrouter-privacy.md)) applies.
- The cost of this request is not added to the footer.
- You cannot reply to an answer: ask again with `/btw`, or ask normally.

Tried with the local model on a simulated screen on macOS. Not tried while the agent is working, nor on Windows. Tests: `tests/ts/comfort.test.ts`, `tests/integration/comfort.py`, `tests/integration/openrouter_privacy.py`.
