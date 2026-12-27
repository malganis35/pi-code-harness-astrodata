# Lot 1 report (2026-12-26)

> **Update, 2026-12-27:** since this report, the repository was pushed and the GitHub pipeline passes on Linux, macOS and Windows ([ci.md](ci.md)). The text below is kept as written.

Lot 1 is built. Everything below was checked on one macOS machine only, with Pi 1.12.0. **Nothing was tried by a person on screen, and nothing on Windows, Linux or WSL.** Nothing has been pushed; the CI has never run.

## What works

| Item | How it was checked |
| --- | --- |
| Bootstrap (`bootstrap.sh`, `bootstrap.ps1`), pinned Pi, create-only configuration | Real install twice in a temporary home; `.ps1` with PowerShell 7 on macOS |
| LM Studio and OpenRouter templates, data collection preference | Inside real Pi with a fake server: a `"deny"` set in `models.json` reaches every OpenRouter request, compaction included. Live: `"deny"` accepted by OpenRouter for one Claude and one open model |
| [`guard`](guard.md) | Table of commands; inside real Pi, checked on disk |
| `/init` | Fake model for loading; local model for behaviour |
| [`/rewind`](rewind.md) (`pi-rewind` 0.5.1) | Inside real Pi on a throwaway repository, checksums compared |
| [`/review`](review.md) | Fake model tries to write; one local-model review found the 3 seeded faults |
| [Benchmark](benchmark.md) | Fake agent, then real runs on the `/init` task |
| [`/free-models`](free-models.md) (added after the report) | Inside real Pi with a fake OpenRouter; not tried with the real one |

`scripts/check.sh` passes. From an empty home, the bootstrap ends with `/init`, `/review` and `/rewind` available.

## Not tested, and why

| Not tested | Why |
| --- | --- |
| Windows, PowerShell 5.1, WSL, a Linux desktop | No such machine here (the checks have run in a Linux container only) |
| GitHub pipeline (macOS, Windows) | No GitHub repository. The Pi integration tests may well fail on the Windows runner. The first GitLab run failed before the checks; the fixed job passed when replayed in the same image with Docker on 2026-12-26 |
| Interactive interface: `guard` questions, `/rewind` menu, Esc Esc, `/review` display | Tests drive Pi through its programmatic mode |
| Benchmark with a real model | Needs approval |
| `pi install` from a Git tag | No remote |

## Deviations from the plan

- The bootstrap does not use Pi's official installers (they cannot pin a version) and does not install Git, Node.js or uv.
- `/rewind` is a third-party package installed by the bootstraps, not our code.
- OpenRouter data collection is **allowed** by default, not denied, so that free models can be used (owner decision).
- `guard` also confirms discarding Git changes, forced branch deletion and `truncate` (owner decision).
- Pi moved from 1.11.0 to 1.12.0 during the lot (owner decision).

## Risks and known limits

- **`guard` is an accident filter, not a sandbox.** A script or a variable gets around it.
- **`/rewind` loses earlier restore points** when a new session starts in the same repository (accepted for Lot 1). It also copies non-ignored untracked files, secrets included, into `.git`.
- **`/init` can write a wrong command** with the local model. Read the file it writes.
- **`/review` sends the diff to the model provider**, and text in the diff can try to steer it.
- The package is installed from this folder: moving or deleting the clone breaks the installation.
- **OpenRouter providers may keep and train on what Pi sends** ([openrouter-privacy.md](openrouter-privacy.md)).
- With little OpenRouter credit, normal use fails with `402`: Pi allows up to 64,000 output tokens by default ([openrouter-privacy.md](openrouter-privacy.md)).

## What the owner has to do

1. Set a spend cap on the key. To use free models that train on inputs, the account-wide setting at <https://openrouter.ai/settings/privacy> must allow them.
2. Add OpenRouter credit, or lower `maxTokens` for the models you use (see the risks above).
3. Install: `PI_LMSTUDIO_MODEL=qwen/qwen3.6-35b-a3b PI_LMSTUDIO_CONTEXT=262144 ./bootstrap.sh` (use the context size really loaded).
4. Go through the checklist below.
5. Decide: a real benchmark run; creating the remote repositories.
6. As planned in the architecture: use Lot 1 on real projects for two weeks before deciding the rest.

## Manual checklist

Use a throwaway Git repository with one committed file and a `.env` containing a made-up value.

### macOS

- [ ] `./bootstrap.sh --dry-run` changes nothing; the real run ends without error; a second run changes nothing.
- [ ] Files you already had in `~/.pi/agent` are unchanged.
- [ ] `pi` starts without an extension warning; `/model` lists LM Studio and OpenRouter.
- [ ] Ask to delete a folder: a question appears. Refuse: the folder is still there. Accept: it is deleted.
- [ ] Ask to show `.env`: blocked, and the value never appears.
- [ ] `/init` writes `AGENTS.md`; its commands are right. In a project with only `CLAUDE.md`, no `AGENTS.md` is created.
- [ ] Ask to change, delete and create files, then `/rewind`, "Session start", "Files only": everything is back.
- [ ] Press Esc twice: note what opens.
- [ ] Seed a fake key in a file, `/review`: it is reported, nothing is modified, then "fix 1" works.

### Windows (native, PowerShell 5.1 then 7)

- [ ] `powershell -ExecutionPolicy Bypass -File .\bootstrap.ps1 -DryRun`, then without `-DryRun`, twice.
- [ ] `pwsh -File .\bootstrap.ps1` behaves the same.
- [ ] `pi` starts from a new terminal and `pi --version` shows 1.12.0 or later.
- [ ] Ask to run `Remove-Item -Recurse` on a folder: a question appears.
- [ ] Ask to show `.env` with `Get-Content`: blocked.
- [ ] `/init`, `/rewind` and `/review` as on macOS.

### WSL and Linux

- [ ] `./bootstrap.sh` twice; `pi` starts.
- [ ] WSL: with `PI_LMSTUDIO_BASE_URL` set to the Windows host, a prompt is answered by LM Studio.
