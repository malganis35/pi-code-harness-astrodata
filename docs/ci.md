# Continuous integration

Both pipelines run the same entry point, `scripts/check.sh`, with `CI=1`. No model and no secret are used. The model benchmark (tasks in `bench/tasks`) is run by hand; its results in `bench/results/` are not versioned.

| | GitHub (`.github/workflows/ci.yml`) | GitLab (`.gitlab-ci.yml`) |
| --- | --- | --- |
| Triggers | Pull requests; pushes to `main`; tags `v*` (`release.yml`) | Merge requests; commits on the default branch; tags `vX.Y.Z` |
| Systems | Linux (`ubuntu-24.04`), macOS (`macos-15`), Windows (`windows-2025`) | **Linux only** (Docker image) |
| Why the difference | GitHub provides hosted macOS and Windows runners | GitLab shared runners are Linux; macOS or Windows needs runners you register yourself |
| Node.js | 22.19.0 (the minimum Pi supports) | 22.19.0 (image `node:22.19.0-bookworm`, pinned by digest) |
| PowerShell | The one preinstalled on the runner (not pinned) | 7.7.1, downloaded and checksummed |
| uv | 0.12.5 | 0.12.5 (installed from PyPI into a throwaway virtual environment) |

## Pinning

- GitHub actions are pinned by full commit SHA with the tag in a comment.
- The GitLab image is pinned by tag **and** content digest.
- Runner labels (`ubuntu-24.04`, `macos-15`, `windows-2025`) are exact versions, not `-latest`. If GitHub retires one, the job will fail with a clear message: update the label then.
- Python and TypeScript tools are pinned in `pyproject.toml`, `uv.lock`, `package.json` and `package-lock.json`. Shell and workflow linters are pinned in `scripts/check.sh`. gitleaks is pinned and checksummed in `scripts/fetch-gitleaks.sh`. PSScriptAnalyzer is pinned by version in `scripts/lint-powershell.ps1`. The bootstrap pins Pi (`vendor/pi`) and chezmoi.

## What each run checks

Python format, lint, types, tests and coverage floor; TypeScript format, lint, types and unit tests; the integration tests (real Pi, fake servers); `shellcheck` and `shfmt`; PowerShell analysis; the bootstrap installed for real, twice, in a temporary HOME (`bootstrap.sh`, or `bootstrap.ps1` on Windows); JSON validity; relative documentation links; workflow and YAML lint; `gitleaks` on history and files; the journal rule for every non-merge commit in the range; the coverage floor ratchet.

The range is the pull or merge request against its target branch, or the pushed commits on the default branch (`CHECK_BASE`).

## Release tags

On a tag, the pipeline runs the same checks, verifies the tag against the versions, then publishes the release ([release.md](release.md)). Only the publishing job may write. The GitHub workflow passed on `v0.1.0` and `v0.1.1`; the GitLab job's results have not been checked.

## Merge method

The journal rule requires every non-merge commit to carry its own `[J-NNN]` ID and add exactly one journal row. **Do not use "squash and merge"**: it would combine several rows into one commit and fail the check on `main`. Use "rebase and merge" or a merge commit.

## Where the repository lives

The main repository is private, on GitLab. A public mirror on GitHub runs the GitHub pipeline.

## Status

Checked on 2026-12-27, at commit `58cfec2` (the head of `main` on the mirror at that time).

- **GitHub: passes on Linux, macOS and Windows.** The last five runs succeeded on all three systems. The two runs before them failed on Windows only; J-025 fixed this.
- **2026-12-27, at `8208363` (Lot 2): the owner reported the CI green.** The results were not read by the agent that wrote this line.

What the Windows job does not cover:

- The unit tests of the bootstrap (`tests/python/test_bootstrap.py`) are skipped, because their fake tools are shell scripts. The real install with `bootstrap.ps1` still runs.
- The symbolic link cases of the `guard` tests are skipped.
- `bootstrap.ps1` runs with PowerShell 7 (`pwsh`), not Windows PowerShell 5.1.

No pipeline covers a real user's machine, WSL, the on-screen interface or a real model.
