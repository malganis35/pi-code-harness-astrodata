# Questions from the model

The model can put multiple-choice questions to you through the `ask_user_question` tool, much like AskUserQuestion in Claude Code. It comes from the third-party package [`@juicesharp/rpiv-ask-user-question`](https://github.com/juicesharp/rpiv-mono) (MIT), pinned to 2.16.0; both bootstraps install it.

## Use

Nothing to type: the model calls the tool when it needs a decision. One call holds 1 to 4 questions with 2 to 4 options each, single or multiple choice. A free-text row is added to each question, `n` adds a note, Tab changes question, Esc declines.

## Limits

- Without an interface (`pi -p`) the tool is removed: the model cannot ask.
- In a small terminal (60x20) with long texts, the question and the preview can scroll out of view.
- With multiple choice, the selected options and your free text reach the model in one comma-separated list.
- A real model has not been tried: whether it asks at the right time is unknown.
- Its dependency `@juicesharp/rpiv-config` is not pinned (see [THIRD_PARTY.md](../THIRD_PARTY.md)).
- It reads an optional `~/.config/rpiv-ask-user-question/config.json` that can change the tool's text sent to the model.

## Remove

`pi remove npm:@juicesharp/rpiv-ask-user-question`, and delete the line that installs it in the bootstraps.

## Tests

`tests/integration/ask_user.py` runs the real Pi with a fake model in RPC mode (dialogs, not the terminal screen) and in print mode. Run on macOS only.
