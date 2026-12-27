# Browser

The agent can open pages, read them, click and type, through [Playwright MCP](https://github.com/microsoft/playwright-mcp) 0.0.88. There is **no web search tool**.

## Setup

The bootstrap adds a `playwright` server to `~/.pi/agent/mcp.json` if none has that name. Its definition is in [home/.chezmoitemplates/playwright.json](../home/.chezmoitemplates/playwright.json). On the first start, npm downloads the server (about 20 MB). It drives **Google Chrome**: install it first.

To turn it off, set `"enabled": false` on the server. Do not delete the entry: the next bootstrap would add it again.

## What protects you

- `--isolated`: the browser keeps no login and no cookie from one session to the next.
- [`guard`](guard.md) asks before every tool that acts: opening an address, clicking, typing. Without an interface they are blocked.
- `browser_run_code_unsafe` (runs any code on your machine) and the tools a web page can declare itself (`browser_webmcp_*`) are hidden.

## Limits

- **A web page can contain instructions meant to trick the agent.** Reading tools run without a question, and `guard` does not filter text. Read what the agent proposes after it has read a page.
- What the agent reads on a page is sent to your model provider.
- The server writes a `.playwright-mcp/` folder in your project (page captures): add it to `.gitignore`.
- A site you are logged into is not reachable this way, on purpose.
- Tried once on macOS with a local page and a fake model. Never tried with a real model, on a public site, on Windows or on Linux.

## Review of candidates (2026-12-27)

Read from the npm packages without running them; documentation, metadata and pattern searches, not a full code review.

| Candidate | Outcome |
| --- | --- |
| `@playwright/mcp` 0.0.88, Apache-2.0 | **Chosen by the owner.** It depends on alpha versions of `playwright` and `playwright-core` |
| `chrome-devtools-mcp` 1.17.0, BSD-3-Clause | Sends usage statistics to Google by default (can be switched off) and needs Chrome |
| `pi-web-access` 0.49.0, MIT | Not adopted: about 35,000 lines, dozens of outside services, search queries go to Exa without any key, can read browser cookies, and Pi loads compiled files that reading the sources does not cover |

In `playwright-core`: no install script; no sign of usage statistics or update checks in a search for the usual names; the addresses found for downloads serve browsers. A tool is declared read-only when its type is `readOnly` or `assertion`. A page's own tools exist only if the browser is started with the WebMCP feature, and the page decides their read-only hint: that is why they are hidden. `utilsBundle.js` (bundled libraries) was only searched for addresses.

## Tests

`tests/integration/web.py`: the server connects in the real Pi, navigation is stopped by `guard` without an interface, the hidden tools cannot be called. No browser is started. By hand: `uv run python tests/live/web.py`.
