# Third-party components

Rule: before reusing any third-party code (including skill-creator), read its license and source, pin its version, and log it here. If the license is unclear or incompatible, do not reuse it.

## Code copied into this repository

None yet.

## Components used or evaluated (not copied)

| Component | Version | License | Use | Status |
| --- | --- | --- | --- | --- |
| `@earendil-works/pi-coding-agent` (Pi) | 1.11.0 | MIT | The agent this harness configures | Used; minimum supported version |
| SkillSpector (NVIDIA) | v2.14.0, commit `507556b02a3025923859f9e6bc3b539d46ef8c4e` | Apache-2.0 | Skill scanner, run as a tool (Step 2.1) | Evaluated in Step 0 |
| `pi-rewind` | 0.5.1 | MIT | Candidate for `/rewind` (Step 1.6) | Candidate; reviewed from its tarball only |
| `pi-workspace-history` | 0.5.4 | MIT | Fallback for `/rewind` | Candidate |
| `pi-web-access` | 0.49.0 | MIT | Web access | Deferred: privacy review first (Step 2.4) |
| `pi-subagents` | 0.91.0 | MIT | Subagents | Not adopted: bundle cannot be reviewed by hand |
| `@modelcontextprotocol/server-everything` | 2.5.0 | see its package | Test MCP server for verification probes only | Not redistributed |

Development tools (run, never bundled): TypeScript, Biome, ruff, mypy, pytest, shellcheck, shfmt, gitleaks. Their versions are pinned in `package.json`, `pyproject.toml` and `scripts/check.sh`.

Details and evidence: [docs/verification.md](docs/verification.md).
