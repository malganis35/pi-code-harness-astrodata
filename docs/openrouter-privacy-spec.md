# Spec: close the gaps of the OpenRouter privacy default

Status: implemented. Step 0 is in [verification.md](verification.md), section s; it added R4.

## Already in place (do not rebuild)

- The bootstrap writes `compat.openRouterRouting.data_collection: "deny"` to `~/.pi/agent/models.json` when no value is there.
- `allow` is opted into with `PI_OPENROUTER_DATA_COLLECTION=allow`; any other value of that variable stops the bootstrap.
- `extensions/openrouter-privacy.ts` adds the preference to the Messages protocol, where Pi drops it. Pi sends it itself with Chat Completions.
- The reviewer's second Pi reloads that extension; `/free-models` probes send the preference.
- Limits are documented in [openrouter-privacy.md](openrouter-privacy.md).

## Goal

1. Apply `deny` when nothing is configured.
2. Never send a request with a value that is neither `allow` nor `deny`.
3. Let the user see the effective mode and where it comes from.

`models.json` stays the only place for this setting: no `harness.json` key, no project-level override.

## Step 0: verify, then STOP

Check in the installed Pi version's types and docs, and prove against the fake server; record the evidence in `docs/verification.md`:

- Which extension API can change the payload of an OpenRouter request on **both** protocols, including compaction, summaries, retries and the reviewer. `before_provider_request` is known not to see compaction and summaries.
- Whether an extension can stop a request before it leaves, and what the user then sees.
- What an extension can read of the configured value and of its source (provider level, model level, `modelOverrides`).

If one of these is not possible, report it and wait for the owner. Do not replace it with a weaker behaviour silently.

## Requirements

### R1. Default applied by the extension

- With no `data_collection` in `models.json`, every covered OpenRouter request carries `deny`, including when the harness is installed as a Pi package only.
- A configured `allow` is sent unchanged. A free model never turns `allow` on.
- Other providers are untouched.

### R2. Invalid value

- A value other than `allow` or `deny` blocks the OpenRouter request before it is sent.
- The error names the file, the key and the two accepted values. It contains no request content and no key.
- Other providers keep working.

A wrong value also makes Pi reject the whole file: R4 covers it.

### R3. Status

- Show: effective mode (`DENY`, `ALLOW` or `BLOCKED`), source (default or `models.json`), and the known limits (images, classifiers, other extensions, account settings).
- Reuse an existing command if one fits; add one only if none does.
- No wording such as "nothing is ever stored": the preference restricts which providers OpenRouter uses, it does not prove what they keep.

### R4. File rejected by Pi

- When Pi cannot read or rejects `models.json`, or cannot build the `openrouter` provider from it, no OpenRouter request leaves, `/free-models` probes included.
- An error about another provider that leaves the file in place does not block.

## Tests

Tests are written first and assert on the requests received by the fake server.

| Case | Expected |
| --- | --- |
| No configuration, both protocols | `deny` sent |
| `allow` configured | `allow` sent |
| Invalid value | no request received, clear error |
| Compaction, tool call, reviewer | same value as a normal request |
| Another provider | payload unchanged |
| `/free-models` with no configuration, then an invalid value | `deny` sent, then no probe |
| Status in each of the three modes | mode and source correct |

## Documentation

`docs/openrouter-privacy.md` (default now also applies to the package alone; new limits), `docs/verification.md`, `docs/architecture.md`, `docs/PROGRESS.md`, `JOURNAL.md`, and the next release notes: a package-only installation changes behaviour, since free models may stop answering.

## Out of scope

Image and classifier requests, extensions that call a model directly, enforcement when the privacy extension fails to load. Only the OpenRouter account setting is enforced on their side.

## Done when

`scripts/check.sh` passes, each row of the table has a test, and the final report separates what was tested, what was not, and what cannot be enforced.
