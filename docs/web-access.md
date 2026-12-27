# Web access and browser: review of candidates (Step 2.4)

**Nothing is installed or configured yet. The choice is the owner's.** Reviewed on 2026-12-27 from the npm packages, downloaded and read without installing or running them. This is a reading of documentation, package metadata and pattern searches, not a full code review.

| | `@playwright/mcp` 0.0.88 | `chrome-devtools-mcp` 1.17.0 | `pi-web-access` 0.49.0 |
| --- | --- | --- | --- |
| What it is | Browser, as an MCP server (Microsoft) | Browser and debugging, as an MCP server (Google) | Pi extension: web search, page reading, video |
| License (npm) | Apache-2.0 | BSD-3-Clause | MIT |
| Size unpacked | 0.1 MB, plus `playwright` and `playwright-core` (19 MB, **alpha** versions) | 9.9 MB, no runtime dependency | 5.4 MB, 9 dependencies |
| Sends by default | Not stated in its README; `playwright-core` **not read** | **Usage statistics to Google**, on; trace addresses to a Google API; an update check on npm | Search queries to third parties: without any key, to Exa |
| To limit it | `--isolated`; allowed and blocked sites (documented as **not** a security boundary) | `--no-usage-statistics`, `--no-performance-crux`, `CHROME_DEVTOOLS_MCP_NO_UPDATE_CHECKS`, `--isolated` | `webSearch.allowedProviders`; hosted page readers off unless allowed |
| Browser | Chrome, Edge, Firefox, WebKit; may need a download | An installed Google Chrome | None needed |
| Logged-in sessions | A profile is kept unless `--isolated` | Same | Can read the cookies of your browser if `allowBrowserCookies` is set |

## What `guard` does with them

- MCP tools are confirmed unless their server declares them read-only and not destructive ([guard.md](guard.md)). In `chrome-devtools-mcp`, 29 tool declarations say read-only and 43 do not; `evaluate_script` does not. The hints of Playwright are in `playwright-core` and were **not read**.
- Read-only tools run without a question and bring page text to the model. **A web page can contain instructions meant to trick it**, and `guard` does not filter text.
- `pi-web-access` adds Pi tools, not MCP tools: `guard` does not look at them.

## Recommendation

1. **Browser: `@playwright/mcp`, pinned, with `--isolated`.** No usage statistics to switch off, and it is not tied to Chrome. Before it is added: read `playwright-core` for what it sends and for its tool hints.
2. **`chrome-devtools-mcp`** is the choice if debugging pages matters more (performance, network), with the three switches above.
3. **`pi-web-access`: not now.** About 35,000 lines, with dozens of outside services, reading of browser cookies and Git cloning. Pi loads its compiled `dist/`, so reading the sources would not be enough.

## Not done

Nothing was run: server listing, the confirmations of `guard` on real browser tools, and behavior on any system are untested.
