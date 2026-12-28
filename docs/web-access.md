# Web access

The agent has two MCP servers: a search, and a browser to open pages.

| Server | What it does | Package |
| --- | --- | --- |
| `ddg` | Searches DuckDuckGo, without an account or a key | [duckduckgo-mcp-server](https://pypi.org/project/duckduckgo-mcp-server/) 0.8.0, run by `uvx` |
| `playwright` | Opens pages, reads them, clicks and types | [Playwright MCP](https://github.com/microsoft/playwright-mcp) 0.0.88, run by `npx` |

## Search

The bootstrap adds a `ddg` server to `~/.pi/agent/mcp.json` if none has that name. Its definition is in [home/.chezmoitemplates/ddg.json](../home/.chezmoitemplates/ddg.json). On the first start, `uv` downloads the server and its dependencies (about 45 packages, 10 to 20 MB).

Only `search` is available. `fetch_content` and `expand_link` are hidden, so that opening a page keeps going through the browser and its confirmation. `--ref-url-threshold 0` keeps every address whole: otherwise long ones become `ref://` tokens that only the hidden tools can read.

**Each search asks for your yes**: the server does not declare `search` read-only, so [`guard`](guard.md) confirms it, and blocks it without an interface (`pi -p`). To stop being asked, add this to your `~/.pi/agent/harness.json` ([permissions.md](permissions.md)); queries then leave without you seeing them:

```json
{ "permissions": { "allow": ["mcp__ddg__search"] } }
```

To turn the search off, set `"enabled": false` on the server. Do not delete the entry: the next bootstrap would add it again.

### Limits of the search

- **Your queries leave the machine** and go to DuckDuckGo. Never put client names, secrets or internal data in them.
- **Results can contain instructions meant to trick the agent.** `guard` does not filter text.
- **It reads DuckDuckGo's web page, not an official API**, and presents itself as Chrome on Windows. Whether DuckDuckGo's terms allow this was not checked.
- **No guarantee of service.** Expect blocking and rate limits (the server itself stops at 30 searches a minute). A timeout looks like "no results".
- **When it is blocked**, the answer advises installing the `[browser]` extra, which imitates Chrome more closely to get through. The harness does not install it: refuse if the agent proposes it.
- **The server is pinned, and its dependencies are frozen at a date** (`--exclude-newer 2026-12-24`): nothing published later is installed. Their code was not reviewed.
- Tried on macOS with a fake model: the server connects, `guard` stops the search without an interface, and one real search returned results once accepted (2026-12-28). Never tried with a real model, on Windows or on Linux. By hand: `uv run python tests/live/web_search.py` (it sends one query).

## Browser

### Setup

The bootstrap adds a `playwright` server to `~/.pi/agent/mcp.json` if none has that name. Its definition is in [home/.chezmoitemplates/playwright.json](../home/.chezmoitemplates/playwright.json). On the first start, npm downloads the server (about 20 MB). It drives **Google Chrome**: install it first.

To turn it off, set `"enabled": false` on the server. Do not delete the entry: the next bootstrap would add it again.

### What protects you

- `--isolated`: the browser keeps no login and no cookie from one session to the next.
- [`guard`](guard.md) asks before every tool that acts: opening an address, clicking, typing. Without an interface they are blocked.
- `browser_run_code_unsafe` (runs any code on your machine) and the tools a web page can declare itself (`browser_webmcp_*`) are hidden.

### Limits of the browser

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

`tests/integration/web.py`: both servers connect in the real Pi, navigation and search are stopped by `guard` without an interface, the hidden tools cannot be called. No browser is started and no search is sent. By hand: `uv run python tests/live/web.py` (browser) and `uv run python tests/live/web_search.py` (one search).
