# Verification log (Step 0)

Evidence for every fact the harness relies on. Each answer gives a confidence level:

- **High**: observed by running code, reproducible with the commands below.
- **Medium**: stated by the shipped documentation or type definitions, not run.
- **Low / Unknown**: not confirmed. Do not build on it without a test.

## Test bed

| Item | Value |
| --- | --- |
| Pi under test | `@earendil-works/pi-coding-agent` **1.11.0** (npm `latest` on 2026-12-25), installed with `npm install` in a throwaway prefix |
| Node.js | v26.14.0 (Pi requires `>=22.19.0`; npm tag `legacy-node20` = 0.74.2 for older Node) |
| OS | macOS (Darwin, arm64). **Windows and WSL were not available**: everything Windows-specific is documentation-level only |
| Isolation | Temporary `HOME` and `PI_CODING_AGENT_DIR` for every run (see `probes/run-probe.sh`). No real configuration was read or written |
| Model | None. A fake local OpenAI-compatible server (`probes/fake-openai.mjs`) replays scripted tool calls. No credits spent |
| Shipped docs | `node_modules/@earendil-works/pi-coding-agent/docs/*.md`, `examples/`, `schemas/*.schema.json` (cited below as `docs/<file>`) |

Observation: the globally installed Pi on the owner's machine is **1.8.0**, three minor versions behind the tested 1.11.0. The harness must pin and document a minimum Pi version.

### How to reproduce

```bash
# 1. Install Pi and the reference MCP server in a throwaway prefix
mkdir -p /tmp/pi-lab && cd /tmp/pi-lab && npm init -y
npm install @earendil-works/pi-coding-agent@1.11.0 @modelcontextprotocol/server-everything@2.5.0

# 2. Run a probe (no model, no network beyond localhost)
export PI_BIN=/tmp/pi-lab/node_modules/.bin/pi
export MCP_EVERYTHING_JS=/tmp/pi-lab/node_modules/@modelcontextprotocol/server-everything/dist/index.js
docs/verification/probes/run-probe.sh docs/verification/probes/scenario-codemode.json json
docs/verification/probes/run-probe.sh docs/verification/probes/scenario-mcp.json json
docs/verification/probes/run-probe.sh docs/verification/probes/scenario-confirm.json print
```

The probe extension (`probes/probe.ts`) logs every `tool_call` and blocks any input containing `BLOCKME`.

### Pitfall found while testing

`pi -p` **hangs forever when stdin is left open** (no output, no error; exit 124 under `timeout`). Always run it with `< /dev/null`, and spawn it with stdin ignored from extensions. This affects `/review`, the benchmark runner and CI. Confidence: high (reproduced 5 times, fixed by `< /dev/null`).

---

## a. Does `tool_call` intercept tools called from Codemode, including MCP tools?

**Yes. Confidence: high** for `bash` and for a stdio MCP server, on Pi 1.11.0.

Evidence (`run-probe.sh scenario-codemode.json json`): a `codemode` script calls `tools.bash(...)` twice. The probe log shows:

```text
tool_call tool=codemode id=call_1   parent=null
tool_call tool=bash     id=call_1/1 parent=call_1   (echo nested-ok)       -> executed
tool_call tool=bash     id=call_1/2 parent=call_1   (echo BLOCKME-nested)  -> blocked
```

The script receives `REJECTED: blocked by probe`: a block inside Codemode is a normal rejection the script can catch, and the command never runs.

Evidence (`scenario-mcp.json`, server `@modelcontextprotocol/server-everything@2.5.0`, `pi mcp list` reports "connected, 17 tools (codemode, global)"): the nested call `tools.mcp__everything__echo(...)` produces `tool_call tool=mcp__everything__echo id=call_1/1 parent=call_1`; the `BLOCKME` one is rejected, the other returns `Echo: hello`.

Documented behavior matching the observation: "Nested calls go through argument validation and the `tool_call` and `tool_result` handlers like model-issued calls ... All of these events carry `parentToolCallId`" (`docs/extensions.md`, "Calling Other Tools").

Consequences for `guard`:

- Match on `event.toolName` only; do not assume `parentToolCallId` is null. Treat nested calls like top-level ones.
- A `codemode` call's own input is JavaScript source: do not pattern-match it for dangerous commands, the real commands arrive as nested `tool_call`s.
- A direct model call to an MCP tool whose exposure is `codemode` (the default) is refused by Pi *before* `tool_call` fires ("not available as a direct tool call"). Nothing runs, so it is not a bypass. With `exposure: direct` it would go through `tool_call` normally (documentation only, **not tested**).
- MCP tool hints (`readOnlyHint`, `destructiveHint`, `openWorldHint`) are readable with `pi.getAllTools()` inside `tool_call` (`docs/extensions.md`, "Tool exposure"). Documentation only, **not tested** against a real server's annotations; hints are not verified by Pi and missing hints default to "may be destructive".
- Errors thrown by a `tool_call` handler block the call (fail-safe) (`docs/extensions.md`, "Error handling").
- Limits: `tool_call` is not fired for unknown tools or invalid arguments (nothing executes then). A model that can run shell commands could start another Pi with `--no-extensions` or a different agent directory: the guard is an accident filter, not a sandbox (as the architecture already says).

## b. Does it intercept the PowerShell tool? What happens without a UI (`pi -p`)?

**PowerShell: probably yes, not tested. Confidence: medium.** `powershell` is a regular built-in tool next to `bash` (`docs/settings.md` "Tools", `docs/cli.md` tool table). The documentation says extension events apply to tool calls generally and lists `powershell` among overridable built-ins (`docs/extensions.md`, "Overriding built-in tools"). It exists only on native Windows and is **off by default** (`defaultTools` must contain it, `docs/windows.md`). `pwsh` is not installed here, so this needs a Windows CI job (Step 1.4).

Consequences: `guard` must parse both POSIX (Git Bash) and PowerShell syntax; on Windows `bash` stays available for `!` commands but those are user-typed, not model calls (`docs/windows.md`).

**Without UI: observed. Confidence: high.**

| Mode | `ctx.mode` | `ctx.hasUI` | Observed |
| --- | --- | --- | --- |
| `pi -p` | `print` | `false` | `ctx.ui.confirm(...)` **returns `false`**, does not throw (`scenario-confirm.json`: log `confirm-result answer=false`) |
| `--mode json` | `json` | `false` | `mode: json, hasUI: false` in the probe log |
| `--mode rpc` | `rpc` | `true` | Documentation only (`docs/extensions.md` "Mode Behavior") |

So "block anything that would need confirmation when there is no UI" works with `if (!ctx.hasUI) return { block: true, ... }`, and also by the fact that `confirm` answers `false`. The guard should check `hasUI` explicitly rather than rely on that default.

Related: in print/JSON/RPC modes the project trust prompt cannot be shown. With the default `defaultProjectTrust: "ask"`, project-local resources (`.pi/`, `.agents/skills/`) are **skipped** (`docs/security.md`, "Project trust without an interactive prompt"). The guard must therefore live in the user-level package, never in a project directory. Confidence: medium (documentation).

## c. Can an extension prevent a skill from loading?

**No single "veto" event was found. Confidence: medium (documentation, nothing run).** Mechanisms that exist:

1. **Quarantine by location (strongest, simplest).** Pi only loads skills from `~/.pi/agent/skills`, `.pi/skills`, `~/.agents/skills/`, project `.agents/skills/` (from cwd up to the repository root), the `skills` setting, packages, and `--skill` (`docs/skills.md`, `docs/settings.md` "Resources"). A directory outside these paths, such as `~/.agents/skills-quarantine/`, is never loaded. Promotion = copying the approved directory into a loaded path.
2. **Filter the advertised skills.** `before_agent_start` exposes `event.systemPromptOptions.skills` and states "Collections are mutable" (`docs/extensions.md`). Not tested; may only affect the system-prompt listing.
3. **Intercept explicit invocation.** The `input` event sees raw `/skill:name` text before expansion and can handle or transform it (`docs/extensions.md`, "input").
4. **Block reads.** `tool_call` on `read` of a path under a skill directory (Pi tells the model where the skill lives and the model loads it with `read`).
5. **Settings:** `enableSkillCommands: false` and `disable-model-invocation: true` in frontmatter only hide skills from automatic selection or commands; they do not stop a `read`.
6. **Embedding API:** `skillsOverride` in `DefaultResourceLoader` filters skills (`examples/sdk/04-skills.ts`); this is the SDK, not an extension hook.

Plan: quarantine by location (1) plus a `read` guard (4) plus a startup check of hashes. Test in Step 2.1 that a skill left in quarantine is absent from the system prompt and from `/skill:` commands.

## d. Exact formats

All three file formats were validated with `jsonschema` against the schemas Pi ships in `schemas/` (`models.schema.json`, `settings.schema.json`, `mcp.schema.json`). A deliberately wrong `models.json` (string `contextWindow`, unknown field) is rejected, so the check is meaningful. Confidence: high for structure.

**`models.json`** (`~/.pi/agent/models.json`, `docs/models-configuration.md`)

- Custom provider: `providers.<id>` with `baseUrl`, `api` (`openai-completions` for LM Studio), `apiKey` (literal, `$NAME` environment variable, or `!command`), `models[]` with `id`, optional `name`, `contextWindow` (**default 128000**), `maxTokens` (**default 16384**), `input`, `reasoning`, `cost`, `compat`.
- The `ARCHITECTURE.md` LM Studio snippet is **valid**. Observed: `pi --list-models lmstudio` prints `lmstudio  example-model  32.8K  16.4K`. Set both `contextWindow` and `maxTokens` explicitly to what LM Studio actually loaded.
- Built-in provider changes: `providers.openrouter.modelOverrides.<model id>` (unknown ids are silently ignored). Provider-level `compat` also exists in the field table.
- OpenRouter routing: `compat.openRouterRouting` accepts `data_collection: "deny" | "allow"` (default `allow`), `zdr` (boolean), `allow_fallbacks`, `require_parameters`, `only`, `ignore`, `order`, `quantizations`, `sort` (schema `models.schema.json`). The architecture snippet is schema-valid.
- **Not verified:** that OpenRouter actually honors `data_collection: "deny"` for a request (needs a key and spends credits: requires owner approval). Also, per-model overrides are silently ignored when the id is mistyped, so the restriction would silently not apply; offline, Pi lists no OpenRouter models without a key ("No models matching openrouter"), so this cannot be checked without one. To evaluate in Step 1.3: setting `compat` at provider level instead of per model, and the account-level OpenRouter guardrail/ZDR setting mentioned in `docs/providers.md` ("reflect guardrails and provider restrictions set in OpenRouter").
- Keys: `OPENROUTER_API_KEY` or `/login openrouter` (`docs/providers.md`). Stored in `<agent-dir>/auth.json`, which must never enter Git.

**`settings.json`** (`docs/settings.md`): `defaultTools` (`["+codemode"]`, `["-bash","+powershell"]` forms), `packages`, `extensions`, `skills`, `prompts`, `themes` (support `!glob`, `+path`, `-path`), `enableSkillCommands`, `defaultProjectTrust` (`ask` | `always` | `never`), `shellPath`, `codemode.mode`. Default tools are `read, bash, edit, write`: **Codemode is not active unless enabled**. Both cases need guarding because users may enable it.

**`mcp.json`** (`~/.pi/agent/mcp.json`, project `.pi/mcp.json` only after trust, `docs/mcp.md`): `mcpServers.<name>` with `command`/`args`/`env`/`cwd` (stdio) or `url`/`headers`/`oauth` (HTTP); `enabled`, `exposure`, `toolExposure`, `description`, `timeout`; `${VAR}` interpolation; server names limited to letters, digits, `_`, `-`; tools named `mcp__<server>__<tool>`. Commands: `pi mcp add|remove|list|login|logout`; `pi mcp list` exits 1 when an entry is invalid or an enabled server is not connected (usable as a bootstrap check). Observed `pi mcp list` output: `everything: connected, 17 tools (codemode, global)`.

**Native commands** (`docs/slash-commands.md`): `/compact`, `/new`, `/session`, `/login`, `/model`, `/tree`, `/fork`, `/clone`, `/reload`, `/mcp`, `/export`, `/trust`. **No `/rewind`, `/usage`, `/context`, `/clear`, `/init`, `/review`**: `/clear` is `/new`; context usage and accumulated cost are in the footer, and `/session` shows token usage and cost (`docs/usage.md`, confidence medium); the others are ours or a package.

## e. Package manifest, version pinning, Node.js

Confidence: medium (`docs/packages.md`), install and `pi list` behavior partly observed.

- Manifest: `package.json` with optional `"pi": { "extensions": [...], "skills": [...], "prompts": [...], "themes": [...] }` (globs and `!` exclusions allowed). Without it, Pi discovers `extensions/`, `skills/`, `prompts/`, `themes/` by convention. The `pi-package` keyword makes a package eligible for the public gallery: **do not add it unless the owner wants the harness listed there**.
- Install and pin: `pi install git:github.com/<owner>/<repo>@<tag>` or `npm:<name>@<exact version>`; "Versioned npm specifications are pinned. Git tags and commits are also pinned". A tag can be moved by its owner; for third-party code prefer a commit hash.
- Resource filtering per package in settings: `{ "source": ..., "extensions": [...], "skills": [], "prompts": [...] }`.
- Dependencies: host packages (`@earendil-works/pi-ai`, `pi-agent-core`, `pi-coding-agent`, `pi-tui`, `typebox`) go in `peerDependencies` with `"*"`, never in `dependencies` (Pi warns otherwise).
- Extensions are TypeScript loaded directly (the probe ran as a `.ts` file with no build step).
- Node.js: Pi 1.11.0 `engines.node >= 22.19.0`. `pi-workspace-history`, `pi-web-access` require the same. Windows needs Git for Windows (Bash) (`docs/windows.md`).
- `pi list` in an empty agent directory prints `No packages installed.` (observed).
- **Not tested:** `pi install` of a git source (needs a pushed repository: Step 1.2 can use a local path, which the docs say is loaded without copying). The official installers were **not run** (they would change the real system). Their commands are documented in `docs/quickstart.md`: `curl -fsSL https://pi.dev/install.sh | sh` (macOS, Linux) and `powershell -c "irm https://pi.dev/install.ps1 | iex"` (Windows). The same page says both installers "pin all dependencies", while `npm install` does not pin transitive dependencies: the bootstrap should prefer the installers (or document the difference). Confidence: medium.
- ARCHITECTURE.md says "Windows ... Git for Windows". Confirmed.

## f. Candidate packages

All versions are from npm on 2026-12-25. Tarballs were downloaded with `npm pack` into a throwaway directory and read, not installed. All four are MIT, none has an install-time script (`preinstall`/`postinstall`/`prepare` absent).

| Package | Use | Version | Size | What the code does | Maintenance | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| `pi-rewind` | `/rewind` | 0.5.1 | 3 files, 1 528 lines | Git checkpoints under `refs/pi-checkpoints/*`; runs `git` through `spawn` (no shell); confirmation before restore; **no network access**; no dependencies | Last publish 2026-12-17 | **Preferred.** Small enough to review fully. Requires a Git repository; leaves refs in the user's repo (to test in 1.6). Not tested here |
| `pi-workspace-history` | `/rewind` | 0.5.4 | One 4 688-line file | Shadow Git index and snapshot commits, uses `pi.exec("git", ...)`, `unlink`, reads `PI_CODING_AGENT_DIR` and home; no outbound network found by grep | Last publish 2026-12-19 | Fallback. Too large to review line by line; weigh against `pi-rewind` in 1.6 |
| `pi-web-access` | web | 0.49.0 | 5.4 MB | Bundles many search/fetch backends; the source references about 25 third-party hosts (Perplexity, Kagi, Brave, Gemini, Baizhi, Bocha, ...) | Last publish 2026-12-17 | **Privacy risk**: queries leave the machine. Needs a setting to restrict providers and a review in 2.4. Not recommended for sensitive projects |
| `pi-subagents` | agents | 0.91.0 | 11.7 MB, bundled/minified `bundle/index.js` (~8.5 MB) | `bin` `install.mjs` runs `git clone`/`git pull` into `~/.pi/agent/extensions/subagent`; the extension itself ships as a bundle | Last publish 2026-12-20 | **Not reviewable by hand.** Do not adopt for Lot 3 without reading its source repository. Pi ships an example `examples/extensions/subagent` that is a better starting point |

The repository URLs in each package's metadata point to personal GitHub accounts. The source of `pi-rewind` and `pi-workspace-history` was read in the published tarball, not in the Git repository: tarball content may differ from the repository. Record the exact version and tarball integrity hash in `THIRD_PARTY.md` when one is adopted.

## g. SkillSpector

Confidence: high for static scans, **unknown for the LLM mode**.

- Source: `https://github.com/NVIDIA/SkillSpector`, license **Apache-2.0** (`LICENSE`, `pyproject.toml`), Python `>=3.12,<3.16`. Latest tag `v2.14.0`, commit `507556b02a3025923859f9e6bc3b539d46ef8c4e`. Note the tag list is not sorted: `git ls-remote` shows `v2.9.6` last alphabetically, use `sort -V`.
- Install, run in an isolated tool directory (`UV_TOOL_DIR`, `UV_TOOL_BIN_DIR`): `uv tool install --python 3.13 "git+https://github.com/NVIDIA/skillspector.git@v2.14.0"` succeeded and `skillspector --version` prints `SkillSpector v2.14.0`.
- Command: `skillspector scan <dir> --no-llm --format json --output <new file>`. The JSON has `risk_assessment` (`score` 0 to 100, `severity`, `recommendation`, `max_issue_severity`), `issues`, `analysis_completeness` (`is_complete`, `coverage_percent`, `total_components`, ...), `execution_successful`.
- Exit codes (README "Exit codes", checked in `cli.py`): `0` completed with score <= 50 and no CRITICAL finding; `1` CRITICAL finding, score > 50, or an incomplete scan due to budget limits; `2` scan failed.

Observed results (`probes/fixtures/`, static mode):

| Input | Exit | Score | Recommendation | Completeness |
| --- | --- | --- | --- | --- |
| Benign skill (`uvx ruff format`) | 0 | 6 | SAFE | complete, 1 component |
| Suspicious skill (prompt injection, `curl \| sh`, key exfiltration) | 1 | 82 | DO_NOT_INSTALL | complete |
| Path that does not exist | 2 | none | usage error | no report |
| Directory **without a `SKILL.md`** | **0** | **0** | **SAFE** | "complete", **0 components** |

Consequences for `skill-gate` (Step 2.1):

1. **A directory with no skill in it scans as SAFE with exit 0.** The gate must itself require a `SKILL.md` and `total_components >= 1`, otherwise a mis-shaped or empty directory is approved. This is a fail-open default.
2. **The exit code cannot implement the 21 to 50 "confirm" band**: exit is 0 for any score up to 50. The gate must read `risk_assessment.score` from the JSON file, and treat a missing or unparsable file, `execution_successful != true`, `is_complete != true` or a non-zero exit 2 as **blocked**.
3. Use a fresh output path per scan (the README says to) and check the exit status before reading the report.
4. `--no-llm` is static analysis only. The LLM mode with `SKILLSPECTOR_PROVIDER=openai_compatible`, `SKILLSPECTOR_COMPAT_BASE_URL` and `SKILLSPECTOR_COMPAT_API_KEY` is documented in the README ("Any OpenAI-compatible endpoint") but **was not run**: it needs LM Studio or a key. It would send skill content to the configured endpoint: local LM Studio keeps it on the machine, OpenRouter does not. Test only with approval.
5. Pin by commit SHA, since upstream tags are alphabetically misleading and a tag can move.

## h. Installation (Step 1.2)

| Fact | Evidence | Confidence |
| --- | --- | --- |
| The official installers cannot install a chosen version: they always fetch `releases/latest` (1.12.0 on 2026-12-25) | Read in `https://pi.dev/install.sh` (`download_managed_install_artifacts`); `install.ps1` uses the same `/latest` URL. Not run | High for `install.sh`, Medium for `install.ps1` |
| `pi.dev/api/installer/releases/<version>/` serves `package.json` and `package-lock.json` per release | Fetched for 1.11.0 | High |
| That lockfile has no integrity hash for the 8 Pi packages; the release metadata has them. 80 hashes agree with our own `package-lock.json`, none differ | Comparison script output | High |
| `npm ci --ignore-scripts` of the completed lockfile gives a working `pi` 1.11.0 | `tests/smoke/smoke_bootstrap.py` | High on macOS |
| `pi install <local path>` twice leaves `settings.json` unchanged; `pi list` and `pi mcp list` exit 0 with an empty configuration | Same smoke test | High on macOS |
| chezmoi `create_` files are never overwritten; `private_` directories become mode 700 | Run with chezmoi 2.75.0 on a temporary HOME | High on macOS |
| chezmoi rewrites its state file on every run, so the bootstrap uses a throwaway one | First smoke run failed on it | High |

Design consequence: the bootstrap does not call the official installers. It installs from the vendored lockfile, which pins the version and every dependency. Such an install is not the installer's "managed" layout, so `pi update` is not expected to update it (not tested): change the pin and run the bootstrap again.

Not tested: `bootstrap.ps1` on Windows (run only with PowerShell 7.7.1 on macOS), Windows PowerShell 5.1, Linux, WSL, `pi install` of a git source.

## i. Models and the OpenRouter restriction (Step 1.3)

All run on 2026-12-26 with a fake local server and a fake key: no model was called.

| Fact | Evidence | Confidence |
| --- | --- | --- |
| Provider-level `compat.openRouterRouting` reaches every OpenRouter chat model object (432 of 432 on 1.11.0, 435 on 1.12.0) | Extension dumping `ctx.modelRegistry.getAll()` | High |
| It is **sent** only with `openai-completions`. The 25 `anthropic-messages` models send no `provider` field | Captured request bodies | High |
| A provider-level `api` in `models.json` does not change the protocol of built-in models | Captured request bodies | High |
| Compaction and branch summaries do not run `before_provider_request` | `dist/core/sdk.js`: `onPayload` is set on the agent loop; `completeSummarization` calls `streamFn` without it | High (read in code) |
| `pi.registerProvider("openrouter", { api: "anthropic-messages", streamSimple })` covers turns and compaction | `tests/integration/openrouter_privacy.py` | High |
| OpenRouter accepts `provider.data_collection` on `/messages` and `/chat/completions` | `https://openrouter.ai/openapi.json`, `ProviderPreferences`; live run by the owner on 2026-12-26, `status=200` on both | High for acceptance; enforcement relies on OpenRouter's documentation |
| The four tool interception probes give the same output on 1.11.0 and 1.12.0 | `probes/run-probe.sh` | High |
| chezmoi loosened existing `600` files to `644` without the `private_` attribute (present in J-005) | `tests/integration/models_merge.py` | High on macOS |

## j. Move to Pi 1.12.0 (2026-12-26)

The pin moved from 1.11.0 to 1.12.0, the owner's version. On 1.12.0: the whole `scripts/check.sh` passes, the four interception probes give the same output as on 1.11.0, and the 80 lockfile hashes shared with our `package-lock.json` agree. Sections a to i keep the version they were observed on.

## k. Guard (Step 1.4, Pi 1.12.0)

| Fact | Evidence | Confidence |
| --- | --- | --- |
| A `tool_call` handler that throws stops the tool | `dist/core/extensions/runner.js` `emitToolCall` has no catch; `agent-session.js` wraps it | Medium (read, not run) |
| Without a UI, over RPC with a UI, from Codemode and on MCP tools, the guard blocks or asks as designed | `tests/integration/guard.py` | High on macOS |
| MCP annotations reach extensions through `pi.getAllTools()` | Same test, with a local two-tool server | High |
| Pi rewrites `~` and `file://` in tool paths, so the guard must do the same | `dist/utils/paths.js` `normalizePath` | High |

## l. `/init` and context files (Step 1.5, Pi 1.12.0)

| Fact | Evidence | Confidence |
| --- | --- | --- |
| In one folder Pi reads only the first of `AGENTS.override.md`, `AGENTS.md`, `CLAUDE.md`, so a new `AGENTS.md` hides `CLAUDE.md` | `dist/core/resource-loader.js` `loadContextFileFromDir`; `tests/integration/init_prompt.py` | High |
| A package prompt listed in `pi.prompts` becomes a command, including with `pi -p` | Same test | High |
| Real runs, local `qwen/qwen3.6-35b-a3b` loaded with 262144 tokens, sample Python project (2026-12-26) | The command files now complete. Earlier wordings ran `uv run pytest` (which created `uv.lock` and `.venv`), and once showed the file in the reply without writing it | High for what was observed |
| Same, final wording, 4 runs | 3 of 3 empty projects: `AGENTS.md` written, nothing else changed. With a `CLAUDE.md`: unchanged, additions proposed | Small sample, one model |
| Quality of the written file, final wording | **The install command was wrong in all 3 runs** (`.[dev]`, although `dev` is a dependency group), not always marked as unverified; steps of the prompt leak into "Do not". Review the file before relying on it | Observed |

## m. `/rewind` with `pi-rewind` 0.5.1 (Step 1.6, Pi 1.12.0)

| Fact | Evidence | Confidence |
| --- | --- | --- |
| No network use, no dependency, `git` run without a shell | All four source files and two helpers of the tarball read; integrity matches the registry | High for the tarball; the Git repository was not compared |
| Its imports of the old `@mariozechner/pi-coding-agent` name are types only and it loads in Pi 1.12.0 | `tests/integration/rewind.py` | High |
| Changed, deleted and created files (tracked and untracked) come back; `HEAD` and `git status` unchanged | Same test, checksums | High on macOS |
| A new session, including `pi -p`, deletes the checkpoints of earlier sessions | `src/index.ts` calls `pruneOldSessions` with nothing kept; same test | High |

## n. `/review` (Step 1.7, Pi 1.12.0)

| Fact | Evidence | Confidence |
| --- | --- | --- |
| `--no-extensions` still loads explicit `--extension` paths; `--tools read,grep,find,ls --no-mcp` leaves only those four | `docs/cli.md`; `tests/integration/review.py` reads the request | High |
| In that process `write`, `bash`, `edit` calls change nothing, and `guard` blocks reading `.env` | Same test | High on macOS |
| `pi -p` shows neither `ui.notify` nor `sendMessage` from a command; `console.log` reaches the terminal | Observed, then the same test | High |
| Real review, local `qwen/qwen3.6-35b-a3b`, seeded change (hard-coded key, emails posted outside, join duplicating orders): all three reported, ranked, in 18 s | 2026-12-26, one run | One sample: not a measure of quality |

## o. `/init` on the benchmark task (Pi 1.12.0, 2026-12-26)

| Model | Passed | Time | Cost | Failure |
| --- | --- | --- | --- | --- |
| `lmstudio/qwen/qwen3.6-35b-a3b` (262144 context) | 1 of 3 | 16 to 22 s | 0 | `pip install -e ".[dev]"` in both failures |
| `openrouter/qwen/qwen3-coder` (paid) | 3 of 3 | 10 to 15 s | 0.012 USD for three | none |
| `openrouter/anthropic/claude-haiku-4.5` (paid) | not measured | | | `402`: credit too low for 8,000 output tokens |
| `openrouter/z-ai/glm-5.3:free`, `openrouter/google/gemma-4-31b-it:free` | not measured | | | `429`: rate-limited upstream (shared free pool), 3 of 3 each |

The check only catches a missing heading and that one wrong command: a pass does not prove the file is right.

## p. Questions from the model (Pi 1.12.0, 2026-12-26)

Seven npm packages and Pi's `questionnaire.ts` example were run in a macOS sandbox (no outside network, temporary home) with a fake model, on 13 criteria taken from Claude Code's AskUserQuestion, each scored 0 to 2. One run per scenario; the scores are a judgement, and no real model was used.

| Candidate | Score /26 |
| --- | --- |
| `@juicesharp/rpiv-ask-user-question` 2.16.0 | 25 |
| `@shiina18/pi-ask-user-question` 0.1.1 | 23 |
| `@eko24ive/pi-ask` 1.2.0 | 23 |
| `pi-ask-user` 0.18.0 | 20 |
| `@mazli/pi-ask-user-question` 1.4.0 | 20 |
| `@ghoseb/pi-askuserquestion` 1.0.1 | 20 |
| `questionnaire.ts` (Pi example) | 14 |
| `@fractary/pi-claude-code` 1.0.3 | 7 |

For `rpiv` 2.16.0: a pattern search found no network call and no install script; it starts a process only for the external editor. `index.ts`, `reconcile.ts`, `rpc-fallback.ts`, `state/external-editor.ts` and `rpiv-config/config.ts` were read; the other files were not.

## q. Continuous integration on GitHub (2026-12-27)

Source: the public GitHub API of the mirror (`actions/runs`, `actions/runs/<id>/jobs`). Job logs were not read (they need a signed-in account), so what each job ran is read from `.github/workflows/ci.yml` and `scripts/check.sh`.

| Run | Commit | Result |
| --- | --- | --- |
| 51918501391 | `a4e2805` | Windows failed at `scripts/check.sh`; Linux and macOS passed |
| 51920429064 | `08a2997` | Windows failed at `scripts/check.sh`; Linux and macOS passed |
| 51921106533 | `04f5f40` | All three passed |
| 51924893317 to 51960466648 | `6c81d2a` to `58cfec2` (four runs) | All runs succeeded |

Confidence: high for the results, medium for what each job covered.

## q2. First release (2026-12-28)

Source: the same public API (`actions/runs/52242635099/jobs`, `releases`). Run 52242635099, on tag `v0.1.0` (`3e154dd`): `scripts/check.sh` jobs passed on Linux, macOS and Windows, then `publish` passed. The API reports release `v0.1.0` with `immutable: true`, published 2026-12-28T07:03:15Z. The tag reached the mirror some time after it was pushed to GitLab; the delay was not measured. The GitLab pipeline and release, the GitHub tag ruleset and the GitLab protected tag were not observed. An attempt to move or delete the tag was not made.

## r. Plan mode (Pi 1.12.0, 2026-12-27)

Two npm packages were run in a macOS sandbox (no outside network, temporary home) with a fake model, on 12 criteria taken from Claude Code's plan mode, each scored 0 to 2. The scores are a judgement, and no real model was used.

| Candidate | Score /24 | Shell while planning |
| --- | --- | --- |
| `@narumitw/pi-plan-mode` 0.68.0 | 19 | 9 of 9 mutating commands refused; other ways through found (below) |
| `@plannotator/pi-extension` 0.29.57 | 15 | 9 of 9 mutating commands ran |

Plannotator also approved a plan by itself without an interface, and let a scripted command of the model approve the plan through its local server. Pi's `plan-mode` example was read, not run.

Ways through `pi-plan-mode` seen in runs: `sort -ro` overwrote a file; `npm test` ran a script that did; text typed in the open review menu was dropped and `Enter` started the implementation.

For `pi-plan-mode` 0.68.0: MIT; no install script; a pattern search of its files and of `pi-tui-kit` 0.80.2 found no network call; a process is started only for the external editor. `tool-policy.ts` was read in part; most files were not. `tests/integration/plan_mode.py` covers the default flow with the draft file, `Stay in Plan mode` and `Implement here` over RPC. The keys of the [tutorial](tutorial.md) were replayed on a simulated screen.

## Verification hooks (Step 2.2, 2026-12-27, Pi 1.12.0, uv 0.12.5)

| Fact | Evidence | Confidence |
| --- | --- | --- |
| `tool_result` can add to the content the model reads | `docs/extensions.md`, "tool_result"; `tests/integration/verify.py` reads the request | High |
| `agent_before_settle` can append a `custom_message` and request one continuation, and fires again after it | `docs/extensions.md`, "agent_start / agent_end / agent_before_settle / agent_settled"; same test, in JSON mode | High |
| An unconditional `continue: true` loops forever, so the extension counts | `docs/extensions.md`, same section | Documentation |
| `getAgentDir()` is exported by `@earendil-works/pi-coding-agent` and gives the agent folder | `dist/index.d.ts` of 1.12.0; `guard` loads with it in `tests/integration/guard.py` | High on macOS |
| In RPC mode a dialog opened in `session_start` is never answered: Pi reads stdin only after that event | `dist/modes/rpc/rpc-mode.js` 1.12.0 (`await rebindSession()` before the line reader); seen as a hang in `tests/integration/guard.py` | High on macOS |
| A `ctx.ui.confirm` in `before_agent_start` is shown and answered, in RPC and in the interface | `tests/integration/guard.py`; the interface replayed on a simulated screen | High on macOS |
| A folder whose `.pi/` holds only `harness.json` is trusted without a question | `dist/core/project-trust.js` 1.12.0; `resolveProjectTrusted` run on such a folder | High on macOS |
| `ui_prompt_start` fires for an extension dialog and does not block it; `agent_settled` marks the end of a run: `needs_attention` is built on both | `dist/core/extensions/runner.js` 1.12.0 (`queueMicrotask`); `tests/integration/hooks.py` | High on macOS |
| `pi.exec` runs without a shell, and a command that is not found or is killed does not report success | `dist/core/exec.js` 1.12.0 | Documentation |
| `agent_before_settle` handlers share `entries`, so `hooks` and `verify` can both send failures back | `emitBoundary` in `runner.js`; not run with both at once | Documentation |
| `uv run <tool>` for an absent tool exits 2 with ``Failed to spawn: `<tool>` ``, and creates `.venv` and `uv.lock` | Run on a temporary project | High on macOS |

## Teaching modes (Step 2.3, 2026-12-27, Pi 1.12.0)

| Fact | Evidence | Confidence |
| --- | --- | --- |
| `before_agent_start` can add a named section to the system prompt through `event.systemPromptOptions.sections`, and remove it by not setting it | `docs/extensions.md`, "before_agent_start"; `tests/integration/teach.py` reads the request | High |
| Entries added with `pi.appendEntry` are found again in a resumed session | Same test, with `--continue` | High |
| A returned `message` with `display: false` reaches the model with the request | `docs/extensions.md`, same section; `/learn` run with the local model | Medium |

## Skill gate (Step 2.1, 2026-12-27, Pi 1.12.0, SkillSpector 2.14.0)

| Fact | Evidence | Confidence |
| --- | --- | --- |
| Removing an entry from `event.systemPromptOptions.skills` in `before_agent_start` keeps the skill out of what the model is told | `tests/integration/skill_gate.py` reads the request | High |
| An `input` handler that returns `handled` stops `/skill:<name>` before it reaches the model | Same test | High |
| Static scores of small samples: `rm -rf` 38, `curl \| sh` 22, `chmod 777` 20, `sudo apt-get` 12, **reading an API key and posting it 6**, a symbolic link to a system file 0 | Real scans, `--no-llm` | High |
| Model-assisted mode with LM Studio (`qwen/qwen3.6-35b-a3b`): `StructuredOutputParseError`, retries, no report after 10 minutes for two one-line skills | One run | Medium |

## Comfort features (Step 2.5, 2026-12-27, Pi 1.12.0)

| Fact | Evidence | Confidence |
| --- | --- | --- |
| An entry added with `pi.appendEntry` and drawn by `pi.registerEntryRenderer` is shown and never sent to the model | `docs/extensions.md`; `tests/integration/comfort.py` reads the next request; simulated screen | High |
| A request made with `ctx.modelRegistry.complete` carries `data_collection` on both OpenRouter protocols | `tests/integration/openrouter_privacy.py`, `/btw` added | High |
| A skill folder listed in `pi.skills` of the package is advertised to the model | `tests/integration/comfort.py` | High |

## Browser server (Step 2.4, 2026-12-27, Pi 1.12.0, @playwright/mcp 0.0.88)

| Fact | Evidence | Confidence |
| --- | --- | --- |
| `toolExposure` set to `hidden`, with a `*` pattern, makes a tool uncallable, also from Codemode | `docs/mcp.md`, "Control tool exposure"; `tests/integration/web.py` | High |
| `guard` stops `browser_navigate` without an interface and asks once with one | Same test; `tests/live/web.py` | High on macOS |
| `pi mcp list` exits 1 when an enabled server is not connected | `docs/mcp.md`; section d | Documentation |

## Search server (J-055, 2026-12-28, Pi 1.12.0, duckduckgo-mcp-server 0.8.0)

| Fact | Evidence | Confidence |
| --- | --- | --- |
| Three tools, `search`, `fetch_content`, `expand_link`, none with annotations | Bare `@mcp.tool()` in `server.py` of the 0.8.0 wheel | High |
| `guard` therefore confirms `search` and blocks it without an interface | `tests/integration/web.py` | High on macOS |
| One real search returns results, after one confirmation | `tests/live/web_search.py`, 2026-12-28, 3 results | High on macOS |
| `--ref-url-threshold 0` keeps addresses whole (default: shortened above 120 characters) | `_display_url` and the argument parser in `server.py` | High, not tried against DuckDuckGo |
| Hosts: `html.duckduckgo.com` for searches, the asked address for `fetch_content`; no file read, subprocess or telemetry found | Reading and pattern search of `server.py`; dependencies not read | Medium |

## Summary of deviations from `ARCHITECTURE.md`

| Item | Finding |
| --- | --- |
| `/rewind` | Not native. `pi-rewind` preferred over `pi-workspace-history` (size and reviewability) |
| `pi-subagents` for Lot 3 | Minified bundle and installer that clones a repository: not adopted without review; use Pi's `examples/extensions/subagent` as a base |
| `pi-web-access` | Many third-party search backends: privacy decision needed for sensitive data |
| `/usage`, `/context`, `/clear` | Not slash commands; `/clear` is `/new`; footer and `/session` show usage and cost (documented) |
| `files-widget` | Not found in the shipped docs or examples; unverified, needs its own look in Step 2.5 |
| `data_collection: deny` | Declared per model it is a silent no-op for a mistyped id, and it is never sent for Anthropic models: declared for the whole provider, plus an extension (section i). Real effect untested |
| `skill-gate` | Needs extra checks (empty directory, JSON score) because SkillSpector fails open on an empty directory and its exit code does not cover the confirm band |
| Pi version | Owner has 1.8.0, tested 1.11.0 |
| `pi -p` | Needs closed stdin |

## Not verified in Step 0

- Anything on Windows or WSL (PowerShell interception, Git Bash, `localhost` from WSL to LM Studio).
- The official `install.sh` and `install.ps1` scripts.
- `pi install git:...@tag` from a real remote.
- Real OpenRouter and LM Studio requests; OpenRouter `data_collection` effect.
- SkillSpector in LLM mode; scores between 21 and 50 (no fixture yet).
- MCP annotations seen from `tool_call` on a real server.
- Behavior of `before_agent_start` skill filtering, and of `/rewind` candidates.
- chezmoi (not installed here).

## Step 3.3: a tool registered by an extension (2026-12-27, Pi 1.12.0)

- `pi.registerTool()` with `promptSnippet` and `promptGuidelines`; a thrown error in `execute` is reported to the model as a failed call (`docs/extensions.md`, "Signaling errors"). **Confidence: high** (`tests/integration/review.py`).
- `typebox` is provided by the host and declared in `peerDependencies` with `"*"` (`docs/packages.md`).
- `before_agent_start` runs once per request of the user: used to reset the review count, as `verify` does.

## s. OpenRouter privacy: what an extension can enforce (Pi 1.12.0, 2026-12-28)

Step 0 of [openrouter-privacy-spec.md](openrouter-privacy-spec.md). Throwaway extensions, the real Pi in RPC and print mode, a temporary `HOME`, a fake key, a local fake server and a dead proxy for every other address. The extensions are not in the repository.

**Found in the current harness.** When `models.json` does not match Pi's schema, Pi prints a warning and ignores the **whole file** (`dist/core/model-config.js`, `ModelConfig.load`). With the present extension, all 8 requests then left **without** any `data_collection`, in two cases: the value `"denny"`, and a valid `"deny"` next to a wrong type in another provider. In a real installation they would go to OpenRouter, where only the account settings apply. Release `0.1.0` has this behaviour; the harness now blocks in both cases (`tests/integration/openrouter_privacy.py`, which also covers a tool call, a compaction, a `--no-extensions` run and `/privacy`). Published as `v0.1.1` (tag on `19f88e0`): `release.yml` run 52257386676 passed and the public API reports the release with `immutable: true`.

| Question | Result |
| --- | --- |
| `before_provider_request` | Not enough: not called for compaction and summaries (section d; `sdk.js` passes it only to session turns). An error thrown by its handler is caught, so it cannot block a request (`runner.js`, `emitBeforeProviderRequest`) |
| `registerProvider(name, { api, streamSimple })` | Not enough: used for one `api` only (`provider-composer.js`, `streamWith`) |
| `registerProvider(provider)` with a wrapper of `ctx.modelRegistry.getProvider("openrouter")`, made at `session_start` | Works on both protocols: the preference was on every request of 2 turns, a side question and a compaction, on the retried request after a 529, and in print mode with `--no-extensions` |
| Block before sending | Works: an error thrown in `onPayload` from that wrapper; no request reached the server. The user sees it as the request's error (seen on a turn and on a compaction) |
| Effective value | `model.compat.openRouterRouting` (provider and model levels already merged by Pi) |
| Source of the value | Not given by the API: the extension must read `models.json` itself (`getAgentDir()`), comments allowed. `ctx.modelRegistry.getError()` tells that Pi rejected the file |

Consequences for the design: the wrapper must block when the file cannot be read or is rejected by Pi, and must not depend on code that can throw while it is installed, since Pi goes on without it.

Not verified: the interactive screen, `/reload` and `/new`, another extension registering `openrouter` afterwards, `/login` with OAuth, the online catalog refresh through the wrapper, branch summaries, cache warming, a turn with a tool call, virtual models, and a `modelOverrides` value. Images and classifiers were left out, as in the spec.

## t. JSON events the benchmark counts (Pi 1.12.0, 2026-12-28)

Observed with the real Pi, this package installed and a fake model that sent `rm -rf build`, then wrote a faulty Python file in a uv project. Confidence: high (one run, both events read in the output).

| Measure | Event |
| --- | --- |
| Turns, tool calls | `turn_end`, and the length of its `toolResults` |
| Block by `guard` | `message_end` of a `toolResult` with `isError`, whose text starts with `guard:` |
| `verify` round | `entry_appended` with `customType` `verify`; its text starts `verify: checks failed (attempt` |
| Tokens and cost | `usage` of each assistant `message_end` |

`docs/json.md` of Pi describes `entry_appended` for `pi.appendEntry()` only; the entries returned from `agent_before_settle` also appear there. Pi reports `0` for cache tokens a provider does not report: a zero there does not prove there was no cache.

## Ruff rules without a configuration (2026-12-28)

`uvx ruff@0.17.8`, temporary `HOME`, on a file with an unused import and `datetime.now(timezone.utc)`:

| Case | Result |
| --- | --- |
| `check`, no configuration | `F401` and `UP017`: the default rules include style advice |
| `check --select E4,E7,E9,F` | `F401` only |
| `check --show-settings`, no configuration, or a `pyproject.toml` without `[tool.ruff]` | No `Settings path:` line |
| `check --show-settings` with `[tool.ruff]`, or an empty `~/.config/ruff/ruff.toml` | `Settings path: "<file>"`; an empty file keeps the default rules |

## Rewriting commands with rtk (2026-12-29)

Pi 1.12.0, `rtk` 0.45.0, temporary `HOME` and agent folder, fake model server, macOS.

| Case | Result |
| --- | --- |
| A `tool_call` handler sets `event.input.command` | The command that runs is the new one, and later handlers read it |
| Extension in `<agent folder>/extensions/` and extension of a package | The agent folder one runs first, so it rewrites before the guard |
| Package extension listed last in `package.json` | Runs after the guard: a `deny` rule on the command as asked still blocks it (`tests/integration/rtk.py`) |
| `rtk rewrite "uv run pytest -v 2>&1 \| tail -80"` | No rewrite: a command with a pipe like this one is left as it is |

`rtk rewrite --help` documents exit 0 with a rewrite and 1 without; the extension written by `rtk init --agent pi` also accepts 3. Not tried: Windows.
