# Progress

Resume point for a new session. Update at every step.

## Done

- **Step 0 - Discovery** (2026-12-25): findings in [verification.md](verification.md). No feature code. No Git repository yet (`git init` is Step 1.1), so Step 0 is not committed and has no journal row.

- **Step 1.1 - in progress** (2026-12-25): skeleton and docs committed (J-001); quality checks and `scripts/check.sh` done (J-002); key wrapper done (J-003); GitHub and GitLab pipelines written (J-004), not yet run.

- **Step 1.2** (2026-12-25, J-005): `bootstrap.sh`, `bootstrap.ps1`, chezmoi source in `home/`, vendored Pi 1.11.0 lockfile, end-to-end test. Verified on macOS only; the Windows paths of `bootstrap.ps1` have never run.
- **Step 1.3** (2026-12-26, J-006): `models.json` merge, `openrouter-privacy` extension, permissions fix for existing files. Live check passed on 2026-12-26 (`200` on both OpenRouter interfaces).
- **Step 1.4** (2026-12-26, J-009): `guard` extension ([guard.md](guard.md)). J-010 added confirmations for discarding Git changes, `git branch -D` and `truncate`.
- **Step 1.5** (2026-12-26, J-011): `/init` prompt and global `AGENTS.md`. The global file only reaches new installs (the bootstrap never overwrites it).
- **Step 1.6** (2026-12-26, J-014): `/rewind` from `pi-rewind` 0.5.1 ([rewind.md](rewind.md)).
- **Step 1.7** (2026-12-26, J-015): `/review` ([review.md](review.md)).
- **Step 1.8** (2026-12-26, J-016): benchmark runner and 8 tasks ([benchmark.md](benchmark.md)), tested with a fake agent. No real run yet.
- **Benchmark with and without the harness** (2026-12-28, J-070 to J-080): [plan](benchmark-plan.md) done. [120 local runs](../bench/experiments/2026-12-28-with-and-without-harness/record.md): overall success about equal (29/60 and 28/60), better on one targeted task, worse where `guard` blocks a deletion, about twice the time. One unexplained error seen only with the harness.

- **J-026, J-029** (2026-12-26): beginner [tutorial](tutorial.md). On-screen steps not walked through by hand.
- **J-028** (2026-12-26): `ask_user_question` from a pinned third-party package ([ask-user.md](ask-user.md)). Not tried with a real model or on Windows.
- **J-035** (2026-12-27): `/plan` from a pinned third-party package ([plan-mode.md](plan-mode.md)). Its shell filter can be passed. Not tried with a real model or on Windows.
- **J-030** (2026-12-26): optional second LM Studio server on another machine. Not tried from a second computer.
- **J-031** (2026-12-26): `guard` recognizes commands behind the `rtk` prefix. Not tried in a real session.

- **Step 2.2** (2026-12-27, J-037): `verify` extension ([verify.md](verify.md)). One run with the local model: a `mypy` error came back and was fixed. Not tried on screen or on Windows.
- **Step 2.3** (2026-12-27, J-038): `/explain` and `/learn` ([teach.md](teach.md)). The local model ignored `/learn` until a reminder was added next to the request. Not tried on screen.
- **Step 2.1** (2026-12-27, J-039): `/skill-gate` ([skill-gate.md](skill-gate.md)), tried with the real SkillSpector 2.14.0 on three samples. The static scan scored a key-sending skill 6 of 100. Subagent comment not built; the scanner is not in the bootstrap. Not tried on screen.
- **Step 2.5** (2026-12-27, J-040): own `/diff`, `/btw` and `html-artifact` skill. Seen on a simulated screen; a page opened on macOS. Not tried on Windows, Linux or WSL.
- **Step 2.4 - review only** (2026-12-27, J-041): three candidates compared ([web-access.md](web-access.md)). Nothing installed. Waiting for the owner's choice.
- **Step 2.4** (2026-12-27, J-042): Playwright MCP added ([web-access.md](web-access.md)).
- **Lot 2 finished** ([lot2-report.md](lot2-report.md)).
- **J-043** (2026-12-27): README, architecture, security page and tutorial brought up to date with Lot 2. The new tutorial steps were not followed by hand.
- **J-044** (2026-12-27): the Windows job failed on a test that wrote into a folder only macOS and Linux had created. Fixed; not yet run on Windows.
- **Settings file and rtk** (2026-12-29, J-086): `--config` on both bootstraps, and `PI_HARNESS_RTK=1` for a command rewrite loaded after the guard. Tested with stand-ins; the Windows bootstrap and a real installation with a file were not run.
- **Machine check-up** (2026-12-29, J-087): `scripts/doctor.py`. Run on one Mac; not run on Windows or Linux.

## Next

- **Lot 3** approved by the owner on 2026-12-27, after a green CI. STOP at the end of the lot.
- **J-047** (2026-12-27): skill-creator after a comparison with Claude's: the check accepts more ways to say when, a trial can start from a project folder, the guide asks for scripts tried on a hard input. The guide change was not re-measured.
- **Step 3.3** (2026-12-27, J-048): `review_change` tool ([review.md](review.md)). One try with the local model: called when asked, not by itself after a two-file change. Not tried on screen or on Windows.
- **Lot 3 closed** (2026-12-27, J-049): student profile dropped ([lot3-report.md](lot3-report.md)). **STOP: waiting for the owner.**
- **J-050** (2026-12-27): README, architecture, security page and tutorial brought up to date with Lot 3. The new tutorial requests were run with the local model, without the interface.
- **J-051** (2026-12-28): step 0 of the permissions and hooks spec: gaps of `guard` closed ([guard.md](guard.md)). Not tried on screen.
- **J-052** (2026-12-28): the harness folder is closed to the agent's writes; `PI_HARNESS_DEV=1` opens it (approved by the owner). Step 0 is complete.
- **J-053** (2026-12-28): step 1 of the permissions and hooks spec: rules in `harness.json` and `/permissions` ([permissions.md](permissions.md)), with the corrections approved by the owner. Tried on a simulated screen, not by hand.
- **J-054** (2026-12-28): step 2 of the spec, user hooks only, as the owner chose ([hooks.md](hooks.md)). Project hooks and their approval are not built. Not tried on screen. **STOP: waiting for the owner.**
- **J-055** (2026-12-28): web search through DuckDuckGo, asked for by the owner, replacing the earlier "no web search" decision ([web-access.md](web-access.md)). One real search returned results (`tests/live/web_search.py`, run at the owner's request, macOS).
- **Step 3.2** (2026-12-27, J-046): own [skill-creator](skill-creator.md), written from scratch by owner decision. Local model: creation and check; no trial with a real model.
- **Step 3.1** (2026-12-27, J-045): own [office skills](office.md). One Excel file made by the local model; no file opened in Office.
- Owner: the steps listed at the end of the [Lot 2 report](lot2-report.md).
- Owner approval: a real benchmark run.
- Lot 1 manual checklist: `/review` on screen.
- Lot 1 manual checklist: `/rewind` and its Esc Esc shortcut on screen, and on Windows.
- `/init` with the local model writes a wrong install command ([verification.md](verification.md), section l): compare models in the Step 1.8 benchmark.
- Lot 1 manual checklist: `guard` in the interactive interface, and on Windows.
- Before tagging a release: check `pi install git:...@<tag>`, including whether it installs the root `package.json` development dependencies.
- For the Lot 1 manual checklist: run `bootstrap.ps1` on native Windows (PowerShell 5.1 and 7).
- CI (checked 2026-12-27, [ci.md](ci.md)): the GitHub mirror passes on Linux, macOS and Windows. No GitLab pipeline result has been checked.

## Decisions from the owner (2026-12-25)

| Topic | Decision |
| --- | --- |
| License | MIT |
| Repository name | `pi-code-harness`. Git identity: the one already configured locally, never written into files |
| Minimum Pi version | 1.12.0 since 2026-12-26 (was 1.11.0); the bootstrap pins it |
| `pi-web-access` | Deferred: not installed by default; code review and provider restriction in Step 2.4 before any decision |
| Live model calls | Local (LM Studio) and OpenRouter allowed with a spend-capped key that the owner supplies. Announce the expected cost before each run; never write the key anywhere |
| CI systems | GitHub hosted runners (Linux, macOS, Windows). GitLab: Linux only; document the difference |
| Windows machine | Not stated: PowerShell and WSL-to-LM-Studio stay "not tested" except through the GitHub Windows job; the Lot 1 report will include a manual checklist |

## Decisions from the owner (2026-12-26)

- `guard` also confirms discarding Git changes, forced branch deletion and `truncate`.
- No Claude session link in commit messages. The nine earlier local commits were rewritten without it (content unchanged, nothing had been pushed).

## Added after Lot 1

- **`/free-models`** (2026-12-26, J-024, owner request): [free-models.md](free-models.md). To do: the owner tries it with a real key.

## Decision: data collection allowed on OpenRouter (owner, 2026-12-26)

The default is now `data_collection: "allow"`, so that free models can be used: free matters more than confidentiality for now. This departs from the mission and the architecture document, which required `"deny"`. To revisit before using the harness on sensitive data.

## Decision: data collection refused again on OpenRouter (owner, 2026-12-28)

This replaces the decision above (J-058): `"deny"` by default, `"allow"` on request with `PI_OPENROUTER_DATA_COLLECTION`. Existing installations keep their value.

## Releases (owner, 2026-12-28)

Tags `vX.Y.Z` on GitLab and GitHub, first one `0.1.0`, made by hand with `scripts/release.py` (`prepare`, then `tag` once CI passes). Done: configuration and script, rehearsed on a throwaway clone; release pipelines and [the guide](release.md). `v0.1.0` published on GitHub on 2026-12-28 as immutable ([verification.md](verification.md), section q2). To do: check the GitLab release and the tag protections on both hosts, which were not observed.

## OpenRouter privacy gaps (2026-12-28, J-065)

Release `0.1.0` sends OpenRouter requests with no restriction when Pi rejects `models.json`. Fixed: [spec](openrouter-privacy-spec.md), [guide](openrouter-privacy.md). The owner tried `/privacy` on screen. `v0.1.1` published on GitHub on 2026-12-28 as immutable ([verification.md](verification.md), section s).

## Known limits to review later

- **`/init` writes wrong commands with the local model** (noted 2026-12-26). `qwen/qwen3.6-35b-a3b` wrote `pip install -e ".[dev]"` in 3 runs of 3 on a small Python project where `dev` is a dependency group, not an extra; it did not always mark it "(not verified)", and prompt steps leaked into "Do not". **Until then:** read `AGENTS.md` before relying on it. **To try:** the same project with another model (local or OpenRouter) in the Step 1.8 benchmark; if only small models fail, document which model to use for `/init`. Detail: [verification.md](verification.md), section l.

- **`pi-rewind` deletes the checkpoints of earlier or parallel sessions** (noted 2026-12-26, [rewind.md](rewind.md)). Owner, 2026-12-26: **accepted for Lot 1**. Revisit after Lot 1: report upstream (needs approval) or keep a patched copy.

## Still open

- The OpenRouter key and its spend cap (owner action) before the `data_collection` check and the benchmark.

## Items in `ARCHITECTURE.md` that no step covers

These were in the original French architecture document but not in the mission steps (the section names below are those of that version). Decide whether to add a step or drop them.

| Item | Where in the architecture | Proposal |
| --- | --- | --- |
| Footer usage and `/session` as replacement of `/usage` and `/context` | "Fonctionnalités reprises" | Document in README only; both are native (verified in `docs/usage.md`) |
| Spend cap on the OpenRouter key | "Confidentialité et coûts" | Owner action: put it in `docs/repository-settings.md` or a setup checklist; cannot be automated without a key |
| Two model profiles (local for routine work, OpenRouter for hard tasks and review) | "Modèles et contexte" | Cover in Step 1.3 templates and docs |
| Declare the real LM Studio `contextWindow` | "Modèles et contexte" | Template placeholder plus a check in Step 1.3; also set `maxTokens` |
| Review variant for courses that applies a grading scale (grade stays with the teacher) | "Revue de code" | Not in Step 1.7; propose a later prompt template or drop |
| "Put into service": use Lot 1 for two weeks on real projects before deciding the rest | "Mise en service" | Already implied by the STOP gate after Lot 1; make it explicit in the Lot 1 report |
| Each extension and MCP server must justify its place | "Modèles et contexte" | Add as a rule in `CONTRIBUTING.md` and `CLAUDE.md` |
| Git tag per validated state | "Mises à jour" | Covered by the update and rollback docs; no automated step |
| Checking Node.js version required by chosen packages | "Points à vérifier" | Done in Step 0: all candidates need `>=22.19.0` |
| Code and license review of each third-party extension | "Points à vérifier" | Continues per step through `THIRD_PARTY.md` |
| `lazygit` as diff option | "Fonctionnalités reprises" | Step 2.5 diff view; decide there |
| `files-widget` | "Fonctionnalités reprises" | Not found in Pi docs; verify or drop in Step 2.5 |
| "Exécuter un conteneur" for untrusted repositories | "Confirmations ciblées" | Document only in `guard` page and `SECURITY.md` (Pi ships `docs/containerization.md`, `examples/extensions/gondolin`) |

## Deviations from the mission prompt so far

- The bootstrap does not use the official Pi installers (they cannot pin a version) and does not install Git, Node.js or uv: it checks them and says where to get them.

Findings that change the design are listed in [verification.md](verification.md#summary-of-deviations-from-architecturemd).
