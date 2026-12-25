# Repository settings to enable by hand

The pipelines cannot turn these on. The owner must do it on each hosting platform.

## GitHub

- **Branch protection on `main`**: require a pull request, require status checks to pass before merging (the `check` jobs for Linux, macOS and Windows), block force pushes and deletion.
- **Secret scanning and push protection**: Settings, Code security.
- **Private vulnerability reporting**: Settings, Code security.
- **Dependabot alerts** (optional): to learn about vulnerable dependencies.
- Actions are pinned by commit SHA in the workflow. Update them deliberately.

## GitLab

- **Protected branch `main`**: merge only through merge requests, no force push.
- **Merge request pipelines must succeed** before merging.
- **Secret detection** and **push rules** (prevent secrets): Settings, Repository / Security.
- **Confidential issues** for security reports.
- The pipeline runs on Linux only unless the owner registers macOS or Windows runners.

## OpenRouter (not a repository setting)

- Use a dedicated key with a low credit limit; delete it when finished.
- In the account privacy settings, turn off training on prompts, and enable zero data retention if available.
- Store the key only in the OS keychain (see [SECURITY.md](../SECURITY.md)).
