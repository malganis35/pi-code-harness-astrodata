# Releases

A release is a tag `vX.Y.Z` on `main`, with its section of `CHANGELOG.md` published on GitLab and on the GitHub mirror. The version is computed by [Commitizen](https://commitizen-tools.github.io/commitizen/) from the commit messages; before 1.0, a breaking change raises the middle number. `v0.1.0` and `v0.1.1` were published on GitHub on 2026-12-28, as immutable. The GitLab pipelines of those tags were not checked.

A published tag is never moved or deleted. A mistake in a release is fixed by releasing `X.Y.Z+1`.

## Before the first release

Enable these by hand ([repository-settings.md](repository-settings.md#releases)). GitHub does not protect a release published before the setting was on.

## Make a release

1. Optional: write `docs/release-notes/X.Y.Z.md` and commit it. It goes above the list of changes.
2. Prepare, from an up-to-date and clean `main`. The two texts are the journal row, in plain words. Without a version, it is computed from the commits.

   ```bash
   uv run python scripts/release.py prepare --summary "<what changed>" --why "<why it matters>"
   ```

3. Read the commit (`git show`), then push it:

   ```bash
   git push origin main
   ```

4. Wait for CI to pass on Linux, macOS and Windows. The script cannot read it: it asks you.
5. Tag and publish:

   ```bash
   uv run python scripts/release.py tag
   git push origin vX.Y.Z
   ```

The script never pushes.

6. Check that the tag reached the GitHub mirror (its Tags page), then that the release appears on GitLab and on GitHub. The mirror can be behind: the GitHub workflow starts only once the tag is there.

## What runs on the tag

Both pipelines check that the tag is on `main` and equals the version in `pyproject.toml`, `uv.lock`, `package.json` and `package-lock.json`, that `CHANGELOG.md` has its section, and run `scripts/check.sh` again. Then they publish the release with that section as its notes.

## When something goes wrong

| Problem | What to do |
| --- | --- |
| CI fails on the release commit, before the tag | Fix it in a normal commit, push, then run `prepare` with the next patch number. The skipped number stays in the changelog with no tag |
| The tag is on GitLab but not on GitHub | Wait, then update the mirror by hand (GitLab: Settings, Repository, Mirroring repositories) and read its error. Check that the GitHub ruleset does not restrict creation. Do not recreate the tag |
| The tag exists locally but was not pushed | `git tag -d vX.Y.Z`, then fix |
| A pipeline fails on the tag for a passing reason (network) | Run the failed jobs again |
| The release itself is wrong | Release the next patch number; never reuse or move the tag |

## Check a published release

```bash
git ls-remote --tags origin
gh release verify vX.Y.Z --repo <owner>/<mirror>
```

`gh release verify` confirms that the release is immutable. It does not cover the source archives GitHub builds by itself. Tags are annotated, not signed.
