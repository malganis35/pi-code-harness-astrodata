# Security

## Reporting a vulnerability

Use the private vulnerability reporting feature of the hosting platform (GitHub "Report a vulnerability", GitLab confidential issue). Do not post exploit details, secrets or proof-of-concept payloads in public issues or merge requests.

## What this project does and does not protect

- The [`guard` extension](docs/guard.md) is an **accident filter, not a sandbox**. A script run by the agent can get around it; its known gaps are listed on that page. For untrusted repositories or unattended work, use a container or another isolation layer.
- The [skill gate](docs/skill-gate.md) reduces the risk of installing a hostile skill. It is a static check, not a guarantee.
- [Permission rules](docs/permissions.md) add your own `deny`, `ask` and `allow` to the guard. They have the same limits: a script gets past them, and can change the rules file.
- [Hooks](docs/hooks.md) run your commands without the guard, once you have accepted them. A hook can run project code the agent wrote.
- The [end checks](docs/verify.md) run the project's code (tests) without asking. Set `PI_VERIFY=0` for a repository you do not trust.
- A [skill-creator](docs/skill-creator.md) trial runs the skill and the model with their tools, on your machine: a new folder is not a sandbox. What the run reads goes to the model provider, including the project folder you copy into it.
- A [review](docs/review.md), by `/review` or asked by the agent, sends the diff to the model provider.
- The [browser](docs/web-access.md) reads web pages, which can contain instructions meant to trick the agent.
- A [web search](docs/web-access.md) sends its query to DuckDuckGo. Its results can contain instructions meant to trick the agent.
- Third-party Pi packages and TypeScript extensions run code inside Pi. Review them before use; each one is pinned and logged in [THIRD_PARTY.md](THIRD_PARTY.md).

## Secrets

- No key, token or credential belongs in this repository. `.gitignore` excludes `.env*`, `auth.json`, `*.key` and `*.pem`; `gitleaks` scans every change in `scripts/check.sh` and in CI.
- The OpenRouter key is stored in the operating system keychain (macOS Keychain; `secret-tool` on Linux) and injected into one command by `scripts/with-openrouter.sh`. The script never prints it. Use a dedicated key with a spending cap and delete it when you are done.
- If a secret is committed by mistake, revoke it first, then clean the history.

## Data sent to model providers

Local models (LM Studio) keep data on the machine; a remote LM Studio (`lmstudio-remote`) receives it over plain HTTP. OpenRouter forwards prompts to upstream providers. By default the harness asks it to use only providers that do not keep them (`data_collection: "deny"`); allowing collection, to use free models, is your explicit choice, and nothing is sent when Pi rejects `models.json` (release `0.1.0` does not block then) ([docs/openrouter-privacy.md](docs/openrouter-privacy.md)). For sensitive data use the local model.
