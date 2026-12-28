# Models and OpenRouter data collection

**By default, the harness asks OpenRouter to use only providers that do not keep or train on what Pi sends** (`data_collection: "deny"`, owner decision, 2026-12-28). Most free models are then unavailable. For personal, student or client data, a local model stays the safer choice.

## Allow collection, to use free models

```bash
PI_OPENROUTER_DATA_COLLECTION=allow ./bootstrap.sh
```

In PowerShell: `$env:PI_OPENROUTER_DATA_COLLECTION = "allow"; .\bootstrap.ps1`. **Providers may then keep what Pi sends and train on it**, including your files as Pi reads them. The choice stays in `~/.pi/agent/models.json` on later runs; take it back with `PI_OPENROUTER_DATA_COLLECTION=deny`.

⚠️ **An installation made between 2026-12-26 and 2026-12-28 has `"allow"`, and the bootstrap keeps it:** it cannot tell it from your own choice. Run `PI_OPENROUTER_DATA_COLLECTION=deny ./bootstrap.sh` once.

## What gets configured

The bootstrap merges these keys into `~/.pi/agent/models.json`. A value you already set is kept.

- **OpenRouter:** `compat.openRouterRouting.data_collection: "deny"` for the whole provider. The extension applies `"deny"` even when nothing is written there, so the harness installed as a Pi package alone refuses collection too.
- **LM Studio:** only when you ask for it:

  ```bash
  PI_LMSTUDIO_MODEL=<id shown by LM Studio> PI_LMSTUDIO_CONTEXT=<loaded context length> ./bootstrap.sh
  ```

  `PI_LMSTUDIO_CONTEXT` must be the length the model is **loaded** with, not its maximum; LM Studio shows it in the model's load settings. `maxTokens` is a quarter of it, at most 16384. A small loaded context (8192, for example) leaves little room once Pi's instructions are in: load at least 32768.

- **LM Studio on another machine,** next to the local one:

  ```bash
  PI_LMSTUDIO_REMOTE_BASE_URL=http://<address>:1234/v1 PI_LMSTUDIO_REMOTE_MODEL=<model id> PI_LMSTUDIO_REMOTE_CONTEXT=<loaded context length> ./bootstrap.sh
  ```

  It appears in `/model` as the provider `lmstudio-remote`. On that machine, LM Studio must be set to serve on the local network. The connection is plain HTTP and what Pi sends goes to that machine: use a machine you trust, over a private network or a VPN.

- **LM Studio from WSL:** `localhost` may not reach a server running on Windows. Pass `PI_LMSTUDIO_BASE_URL=http://<Windows host address>:1234/v1`; `ip route show default` in WSL usually shows that address. Not tested: no WSL machine was available.

## What the extension does

`extensions/openrouter-privacy.ts` wraps Pi's OpenRouter provider when a session starts, so every chat request, on both wire protocols, with compaction, summaries, retries and the reviewer, carries `data_collection`:

- what `models.json` says for that model, `"allow"` or `"deny"`;
- `"deny"` when it says nothing.

**When Pi rejects `models.json`, nothing is sent to OpenRouter.** Any mistake in the file, even in another provider, makes Pi ignore all of it, a `"deny"` included. The request fails with the key to check; fix the file that Pi's warning names. Release `0.1.0` does not do this: there, a broken file sends requests with no restriction.

`/privacy` shows what is in force (`DENY`, `ALLOW` or `BLOCKED`) and whether it comes from `models.json` or from the harness default.

Pi itself sends `openRouterRouting` only with the Chat Completions protocol, so without the extension Anthropic models would lose it without a warning. `tests/integration/openrouter_privacy.py` runs the real Pi against a local fake server for `"deny"`, nothing configured, `"allow"` and a rejected file.

## Limits of a `"deny"`

- The account-wide setting in [OpenRouter privacy settings](https://openrouter.ai/settings/privacy) is separate and is enforced by OpenRouter. It is the only protection that does not depend on this computer. If it disables providers that train on inputs, it also blocks them when `models.json` says `"allow"`: to use such free models, allow collection in both places.
- If the extension does not load (`pi -ne`, a load error, the package removed), nothing is added or blocked.
- Image and classifier requests are not covered.
- An extension that calls the model libraries or OpenRouter directly, or that registers the `openrouter` provider again after this one, is not covered.
- Tried by hand by the owner (2026-12-28): `/privacy` on screen, before and after `/new`. Not tried: `/reload` and a sign-in with OAuth.
- Verified: what Pi **sends**, and that OpenRouter accepts it. That it enforces it is stated by their API reference. It does not prove what a provider keeps.

## Free models

Models whose id ends in `:free` cost nothing: `/model` in Pi lists them. OpenRouter limits them to 20 requests a minute and 50 a day, or 1,000 a day once 10 credits have been bought (read on their limits page on 2026-12-26). One Pi task takes several requests. [`/free-models`](free-models.md) shows which ones answer now.

## Live check of `"deny"` (paid, by hand)

```bash
scripts/with-openrouter.sh tests/live/openrouter_live.sh
```

Two tiny requests, well under 0.05 USD. A line `SENT ... provider={"data_collection":"deny"} status=200` for both models means OpenRouter accepted the restriction. Answers are capped at 64 tokens.

First real run (owner, 2026-12-26): both requests left with the restriction and OpenRouter answered `402` (not enough credit for the 64,000 allowed output tokens Pi asked for), so acceptance was not observed. The cap was added after it.

Second run, same day: `status=200` for both (`anthropic/claude-haiku-4.5` on `/messages`, `qwen/qwen3-coder` on `/chat/completions`). **OpenRouter accepts the restriction on both interfaces.** Which upstream provider then served the request, and its data policy, were not observed.

**The same applies to normal use:** with a small balance, OpenRouter refuses a request whose allowed output it cannot cover. Add credit, or lower `maxTokens` with `modelOverrides` in `models.json`.

## Keys

No key is written to `models.json`. Use `/login` in Pi, or the `OPENROUTER_API_KEY` environment variable.
