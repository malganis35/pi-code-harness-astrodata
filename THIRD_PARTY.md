# Third-party components

Rule: before reusing any third-party code (including skill-creator), read its license and source, pin its version, and log it here. If the license is unclear or incompatible, do not reuse it.

## Code copied into this repository

No source code. One generated file set:

| Files | Origin | License |
| --- | --- | --- |
| `vendor/pi/package.json`, `vendor/pi/package-lock.json` | Published by the Pi project for its installer (`pi.dev/api/installer/releases/1.12.0`, source commit `145f6b3a1f9239e82e587ad60a17290227ae1b55`). Integrity hashes of Pi's own packages added from the same release metadata | MIT (Pi) |

## Components used or evaluated (not copied)

| Component | Version | License | Use | Status |
| --- | --- | --- | --- | --- |
| `@earendil-works/pi-coding-agent` (Pi) | 1.12.0 | MIT | The agent this harness configures | Used; minimum supported version |
| chezmoi | 2.75.0 | MIT | Applies the configuration; downloaded by the bootstrap after a SHA-256 check if not already installed | Used |
| SkillSpector (NVIDIA) | v2.14.0, commit `507556b02a3025923859f9e6bc3b539d46ef8c4e` | Apache-2.0 | Skill scanner, run as a tool (Step 2.1) | Evaluated in Step 0 |
| [`pi-rewind`](https://github.com/arpagon/pi-rewind) | 0.5.1 | MIT | `/rewind` ([docs/rewind.md](docs/rewind.md)), installed by the bootstraps with `pi install`, not copied here | Adopted 2026-12-26: all source files of the tarball read; `sha512-5VjafGAfUaxk6uPZqxwWDAjZDs45JodUrf9jlMtYoiRQSSa1pkjF9XVkyYBea5lPV1WQWgOQY+a4ElRCC3xlHg==` (recorded, not re-checked at install) |
| [`@juicesharp/rpiv-ask-user-question`](https://github.com/juicesharp/rpiv-mono) | 2.16.0 | MIT | `ask_user_question` tool ([docs/ask-user.md](docs/ask-user.md)), installed by the bootstraps with `pi install`, not copied here | Adopted 2026-12-26 after a comparison with six other packages and Pi's example ([docs/verification.md](docs/verification.md), section p); not every source file was read; `sha512-xUXndMiLYYIIvQX9DWL357796Ub7Ji/3d1NTNtZ/kH1tUvGingJvWoBSxS2FaUgAOLPU0QK/zG4tvuBEQ3lQ8w==` (recorded, not re-checked at install). Its dependency `@juicesharp/rpiv-config` (MIT) is declared as `^2.16.0`, so **it is not pinned** |
| [`@narumitw/pi-plan-mode`](https://github.com/narumiruna/pi-extensions) | 0.68.0 | MIT | `/plan` ([docs/plan-mode.md](docs/plan-mode.md)), installed by the bootstraps with `pi install`, not copied here | Adopted 2026-12-27 after a comparison with Plannotator ([docs/verification.md](docs/verification.md), section r); not every source file was read; `sha512-KAFwTaxMvpeyGQ+8v2NAX6O56uRxnB2aK+Bnl/NxsqeOFzcE8tgsKo7D0QhP1JXhQ43pv9WUZkeUbQSKDDN21g==` (recorded, not re-checked at install). Its dependency `@narumitw/pi-tui-kit` (MIT) is declared as `^0.80.0`, so **it is not pinned** (0.80.2 tested) |
| [RTK](https://github.com/rtk-ai/rtk) (`rtk`) | not pinned: your installed version (0.45.0 tested) | see its repository | Optional command rewriting (`PI_HARNESS_RTK=1`), run as a tool | Not installed, not redistributed, source not reviewed |
| `pi-workspace-history` | 0.5.4 | MIT | Was the fallback for `/rewind` | Not used |
| `pi-web-access` | 0.49.0 | MIT | Web access | Not adopted after review (2026-12-27, [docs/web-access.md](docs/web-access.md)) |
| `pi-subagents` | 0.91.0 | MIT | Subagents | Not adopted: bundle cannot be reviewed by hand |
| `@modelcontextprotocol/server-everything` | 2.5.0 | see its package | Test MCP server for verification probes only | Not redistributed |
| SkillSpector | 2.14.0, commit `507556b` | Apache-2.0 | Scanner run by `skill-gate`; installed by the user | Not redistributed |
| `@playwright/mcp` (with `playwright`, `playwright-core` 1.67.0-alpha-2026-12-17) | 0.0.88 | Apache-2.0 | Browser MCP server, run through `npx` | Not redistributed |
| `duckduckgo-mcp-server` | 0.8.0 | MIT | Search MCP server, run through `uvx` | Not redistributed. `server.py` read in part, not the dependencies; 46 packages across platforms under MIT, BSD, Apache-2.0, PSF, ISC and MPL-2.0 (`certifi`), frozen at 2026-12-24; wheel `sha256 d7875b1affa84f50718135ad9da728b45c4eac701f37020fbbc9240ef7a0f7db` (recorded, not re-checked at install) |
| `python-docx`, `python-pptx`, `openpyxl` | 1.2.0, 1.0.2, 3.1.5 | MIT | Used by the office skills, fetched by `uv`; with `lxml` (BSD-3-Clause), `pillow` (MIT-CMU), `XlsxWriter` (BSD-2-Clause), `et-xmlfile` (MIT), `typing-extensions` (PSF-2.0) | Not redistributed |

## Development tools (run during checks, never bundled or redistributed)

Versions are pinned in `package.json`, `pyproject.toml`, `scripts/check.sh` and `scripts/fetch-gitleaks.sh`. Licenses below come from each package's registry metadata, except gitleaks (read in its release archive) and ShellCheck (upstream project).

| Tool | Pinned version | License | Notes |
| --- | --- | --- | --- |
| TypeScript | 7.1.2 | Apache-2.0 | |
| Biome | 2.6.12 | MIT OR Apache-2.0 | Markdown is excluded: it widens table columns |
| `@types/node` | 22.19.0 | MIT | |
| ruff | 0.17.8 | MIT | |
| Commitizen | 4.21.1 | MIT | Computes the version and writes the changelog, through `scripts/release.py`. Its dependencies (versions in `uv.lock`, not age-limited) are under MIT, BSD and Apache licences |
| mypy | 2.5.0 | MIT | |
| pytest, pytest-cov | 9.2.0, 7.1.0 | MIT | |
| yamllint | 1.38.0 | GPL-3.0-or-later | Run as a tool only; no code is copied or linked |
| `shellcheck-py` (wraps ShellCheck) | 0.12.0.1 | MIT wrapper; ShellCheck itself is GPL-3.0 | Run as a tool only |
| `shfmt-py` (wraps shfmt) | 4.3.0 (shfmt 3.15.0) | MIT AND BSD-3-Clause | |
| `actionlint-py` | 1.7.12.25 | MIT | |
| PSScriptAnalyzer | 1.25.0 | MIT | Saved from the PowerShell Gallery into `.tools/`; pinned by version, no checksum of our own |
| PowerShell | 7.7.1 | MIT | GitLab job only; downloaded after a SHA-256 check |
| gitleaks | 8.30.1 | MIT | Downloaded by `scripts/fetch-gitleaks.sh` into `.tools/` (ignored by Git) after a SHA-256 check. The checksums were copied from the release's own checksums file, so this is trust on first use, not an independent signature |

Details and evidence: [docs/verification.md](docs/verification.md).
