# Repository settings to enable by hand

The pipelines cannot turn these on. The owner must do it on each hosting platform.

## GitHub

- **Branch protection on `main`**: require a pull request, require status checks to pass before merging (`check (ubuntu-24.04)`, `check (macos-15)`, `check (windows-2025)`), block force pushes and deletion.
- **Merge method**: disable "Squash and merge"; allow "Rebase and merge" or merge commits. Squashing breaks the one-journal-row-per-commit rule (see [ci.md](ci.md)).
- **Secret scanning and push protection**: Settings, Code security.
- **Private vulnerability reporting**: Settings, Code security.
- **Dependabot alerts** (optional): to learn about vulnerable dependencies.
- Actions are pinned by commit SHA in the workflow. Update them deliberately.

## GitLab

- **Protected branch `main`**: merge only through merge requests, no force push.
- **Merge request pipelines must succeed** before merging.
- **Merge method**: use fast-forward or merge commits; do not squash (see [ci.md](ci.md)).
- **Secret detection** and **push rules** (prevent secrets): Settings, Repository / Security.
- **Confidential issues** for security reports.
- The pipeline runs on Linux only unless the owner registers macOS or Windows runners.

## Releases

Before the first release ([release.md](release.md)):

- **GitHub, Settings, Releases: enable release immutability.** It applies only to releases published afterwards.
- **GitHub, a ruleset on tags `v*`** that blocks update and deletion. Do **not** restrict creation: the mirror must be able to push new tags.
- **GitLab, Settings, Repository, Protected tags:** `v*`, allowed to create: Maintainers. This prevents mistakes; a maintainer can still delete the tag in GitLab, so the immutable copy is the GitHub one.
- **The mirror** from GitLab to GitHub must carry tags. Its token must also be allowed to push workflow files.

## OpenRouter (not a repository setting)

- Use a dedicated key with a low credit limit; delete it when finished.
- In the account privacy settings, turn off training on prompts, and enable zero data retention if available.
- Store the key only in the OS keychain (see [SECURITY.md](../SECURITY.md)).
