# Tutorial: Pi with this harness, for Claude Code users

You will install [Pi](https://pi.dev), a terminal coding agent, with this repository's configuration, then use every feature of it on a small example project. Allow about an hour.

You need to know Claude Code and basic Git. You do not need to know Pi.

> **What was tried (macOS, 2026-12-26):** the example project, the installation, and `/init`, the bug fix, the two `guard` refusals and `/review` with a local model, without the interface. The on-screen steps (confirmation window, `/rewind`, `/free-models` against the real OpenRouter, keyboard shortcuts, the questions from the model) come from the documentation and automated tests, and have not been walked through by hand. If something differs, please report it.
>
> **Added on 2026-12-27:** the steps on automatic checks, teaching modes, `/diff` and `/btw`, HTML pages, the browser and skills (5.4 to 5.8). Their features are tested automatically, but **nobody has followed these steps as written**, and the browser was never tried on a public site.
>
> **Also added on 2026-12-27:** Office files (5.7), writing a skill with the agent (5.8) and a review asked in plain words (5.11). The Excel request, then writing, approving and using the `region-report` skill, were tried with a local model, without the interface; trying a skill on cases and the rest of the new text were not.
>
> **Added on 2026-12-28:** your own rules and hooks (5.9) and the web search (5.7). The features are tested automatically, but **nobody has followed these steps as written**.
>
> **Added on 2026-12-29:** the settings file, rtk and the machine check-up (step 2). On macOS, the check-up was run and the settings file was tried with `--dry-run` only; **no real installation was made with it**, and nothing of this was run on Windows or Linux.

1. [Pi for a Claude Code user](#1-pi-for-a-claude-code-user)
2. [Install](#2-install)
3. [Choose a model](#3-choose-a-model)
4. [Create the example project](#4-create-the-example-project)
5. [Guided tour](#5-guided-tour)
6. [Cheat sheet](#6-cheat-sheet)
7. [Troubleshooting and uninstall](#7-troubleshooting-and-uninstall)

## 1. Pi for a Claude Code user

The idea is the same: you type in a terminal, the model reads files, edits them and runs commands.

| In Claude Code | In Pi with this harness |
| --- | --- |
| `claude` | `pi` |
| `claude --continue` | `pi --continue` |
| `CLAUDE.md` | `AGENTS.md`. Pi also reads `CLAUDE.md`, but only in a folder that has no `AGENTS.md`. |
| `/init` | `/init` (added by the harness) |
| Permission prompts | **Pi does not ask before each tool call.** The harness adds `guard`, which confirms or blocks only the risky ones. You can add your own rules in `harness.json` ([permissions.md](permissions.md)). |
| `Shift+Tab` changes the permission mode | `Shift+Tab` changes the thinking level |
| `/rewind` | `/rewind` (a third-party package, installed by the harness) |
| `/review` | `/review` (added by the harness); you can also ask for a review in plain words |
| Multiple-choice questions (AskUserQuestion) | `ask_user_question` (a third-party package, installed by the harness; [ask-user.md](ask-user.md)) |
| Plan mode (`Shift+Tab`) | `/plan start` (a third-party package, installed by the harness; [plan-mode.md](plan-mode.md)) |
| `/clear` | `/new` |
| Hooks | The Python the agent writes is checked without any setup ([verify.md](verify.md)); your own commands go in `harness.json` ([hooks.md](hooks.md)) |
| Explanatory and learning output styles | `/explain`, `/learn` ([teach.md](teach.md)) |
| `/diff`, `/btw` | Same names ([diff.md](diff.md), [btw.md](btw.md)) |
| Web search, browser | A DuckDuckGo and a Playwright MCP server, added by the harness ([web-access.md](web-access.md)) |
| Skills | `/skill-gate` scans a skill first ([skill-gate.md](skill-gate.md)); `/skill:skill-creator` writes one |
| Word, Excel, PowerPoint | Built-in skills of the harness ([office.md](office.md)) |
| `/resume`, `/compact`, `/model`, `/login` | Same names |
| `!command` | `!command`, or `!!command` to keep the output away from the model |
| `@file` | `@file` |
| `Esc` to stop | `Esc` to stop |

The biggest difference: **you bring the model.** It can run on your machine (LM Studio) or be rented through OpenRouter.

## 2. Install

### Prerequisites

- Git (on Windows, [Git for Windows](https://git-scm.com/download/win), which includes Git Bash)
- [Node.js](https://nodejs.org) 22.19 or later
- [uv](https://docs.astral.sh/uv/)
- For the browser step only: [Google Chrome](https://www.google.com/chrome/)

Check them:

```bash
git --version
node --version
uv --version
```

### Run the bootstrap

```bash
git clone <repository-url> pi-code-harness
cd pi-code-harness
./bootstrap.sh --dry-run     # shows what would happen, changes nothing
./bootstrap.sh
```

To stay on a fixed version, use `git clone --branch v0.1.0 <repository-url> pi-code-harness`, with the number of the release you want. Avoid `v0.1.0` with OpenRouter: it has a [privacy gap](openrouter-privacy.md#what-the-extension-does), fixed in `0.1.1`.

If you will use LM Studio, you can give its address and model in this same run: see [step 3A](#a-local-model-with-lm-studio).

On native Windows, in PowerShell: `.\bootstrap.ps1 -DryRun`, then `.\bootstrap.ps1`. The automatic checks run this install on a Windows runner, but nobody has tried it on a personal Windows machine; macOS is the safer choice.

The script installs Pi if you do not have it, adds the harness commands, and creates the configuration in `~/.pi/agent` without overwriting files you already have. Running it again is safe. **Keep the cloned folder**: Pi loads the harness from it.

Check the result:

```bash
pi --version     # 1.12.0 or later
pi list          # your clone, pi-rewind, rpiv-ask-user-question and pi-plan-mode
pi mcp list      # playwright and ddg: connected (the first time, npm and uv download them)
```

If `pi` is not found, add `~/.local/bin` to your `PATH` and open a new terminal.

### Check the machine

From the harness folder:

```bash
uv run scripts/doctor.py
```

It lists the tools, what Pi loads, the models and the harness settings, and changes nothing. Its first line explains the marks: ❌ needs you, ⚠️ is worth a look (Pi still works), ➖ is absent but optional. Before the installation it reports that the harness is missing, which is expected.

### Reuse your settings (optional)

On a machine that is set up, save its settings:

```bash
uv run scripts/doctor.py --write-config
```

This writes `~/.dotfiles/.picode.config`, without any key (`--force` replaces an existing file). Read it, then keep it with your own files, not in this repository. On the next machine, **adapt the model and its context length** to that machine, and give the file to the bootstrap:

```bash
./bootstrap.sh --config ~/.dotfiles/.picode.config
```

On Windows: `.\bootstrap.ps1 -Config $HOME\.dotfiles\.picode.config`.

### Shorter command output with rtk (optional)

[RTK](https://github.com/rtk-ai/rtk) shortens what some commands print before the model reads it. Install it first, then:

```bash
PI_HARNESS_RTK=1 ./bootstrap.sh
```

`PI_HARNESS_RTK=0` turns it off again, and `RTK_DISABLED=1 pi` for one session. Do not also use `rtk init --agent pi`: its extension rewrites commands before `guard` sees them (delete `~/.pi/agent/extensions/rtk.ts` if you did). The gain varies: many commands, those cut with `| tail` among them, are left as they are.

## 3. Choose a model

Pick one of these to start. You can add the others later and switch with `/model`.

| Option | Cost | Where your code goes | Good for |
| --- | --- | --- | --- |
| A. Local (LM Studio) | Free | Stays on your machine | Private code. Needs a powerful machine. |
| B. OpenRouter, paid model | Cents per task | A provider, asked not to keep it | The most reliable results |
| C. OpenRouter, free model | Free | A provider, which **may keep it and train on it** | Learning, throwaway code |

> **Privacy.** This harness sends `data_collection: "deny"` to OpenRouter: B works, C needs you to allow collection (below). With C, do not use personal or client data. An installation made before 2026-12-28 may still send `"allow"`: see [openrouter-privacy.md](openrouter-privacy.md).

### A. Local model with LM Studio

First decide where LM Studio runs, seen from the machine where you install Pi:

| LM Studio runs | Address to use | Variables that start with | Name in `/model` |
| --- | --- | --- | --- |
| on this machine | `localhost` (the default, nothing to give) | `PI_LMSTUDIO_` | `lmstudio` |
| on another machine only | `<address>` of that machine | `PI_LMSTUDIO_`, plus `PI_LMSTUDIO_BASE_URL` | `lmstudio` |
| on both | `localhost` and `<address>` | `PI_LMSTUDIO_` and `PI_LMSTUDIO_REMOTE_` | `lmstudio` and `lmstudio-remote` |

1. In [LM Studio](https://lmstudio.ai), download a model that can use tools, and load it with a context length of **at least 32768**.
2. Start LM Studio's local server. If Pi runs on another machine, also allow serving on the local network.
3. From the machine where you install Pi, find the model id (replace `localhost` with `<address>` for another machine):

   ```bash
   curl http://localhost:1234/v1/models
   ```

4. From the harness folder, run the bootstrap with the line for your case. It can be your first installation. Give the context length the model is **loaded** with.

   LM Studio on this machine:

   ```bash
   PI_LMSTUDIO_MODEL=<model id> PI_LMSTUDIO_CONTEXT=<context length> ./bootstrap.sh
   ```

   LM Studio on another machine only:

   ```bash
   PI_LMSTUDIO_BASE_URL=http://<address>:1234/v1 PI_LMSTUDIO_MODEL=<model id> PI_LMSTUDIO_CONTEXT=<context length> ./bootstrap.sh
   ```

   Another machine, added next to the one on this machine:

   ```bash
   PI_LMSTUDIO_REMOTE_BASE_URL=http://<address>:1234/v1 PI_LMSTUDIO_REMOTE_MODEL=<model id> PI_LMSTUDIO_REMOTE_CONTEXT=<context length> ./bootstrap.sh
   ```

   In PowerShell, set each variable first (`$env:PI_LMSTUDIO_BASE_URL = "http://<address>:1234/v1"`), then run `.\bootstrap.ps1`.

With another machine, your code goes to it over unencrypted HTTP: use a private network or a VPN. To change the address later, run the line again.

### B and C. OpenRouter

1. Create a key on [openrouter.ai](https://openrouter.ai) and **set a spend cap** on it.
2. Start `pi`, type `/login`, choose OpenRouter, paste the key. Never write a key in a file of your project. Then type `/privacy`: it shows whether collection is refused.
3. Type `/model` and pick a model.

For free models, first allow collection, from the harness folder:

```bash
PI_OPENROUTER_DATA_COLLECTION=allow ./bootstrap.sh
```

Then also enable "Allow free endpoints that train on request data" in [OpenRouter's privacy settings](https://openrouter.ai/settings/privacy). Leave the other options off. Then use one of these:

- **`openrouter/free`**, a model in `/model`: OpenRouter picks a free model at random **for each request**. Easy, but quality varies.
- **`/free-models`**: tests up to 8 free models and lets you choose one that answers right now. See [free-models.md](free-models.md).

Free models are often busy (error `429`) and limited to 50 requests a day (1,000 once you have bought 10 credits). One task takes several requests.

## 4. Create the example project

A tiny sales report with a bug hidden in the data: one order appears twice, so revenue is wrong. Paste this whole block in a terminal (Git Bash on Windows):

<!-- example-project -->
```bash
mkdir shop-report && cd shop-report

cat > orders.csv <<'EOF'
order_id,region,amount
1001,north,120.00
1002,south,80.50
1003,north,45.00
1003,north,45.00
1004,west,200.00
EOF

cat > report.py <<'EOF'
"""Revenue per region."""

import csv
from pathlib import Path


def load(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def revenue_by_region(rows: list[dict[str, str]]) -> dict[str, float]:
    totals: dict[str, float] = {}
    for row in rows:
        totals[row["region"]] = totals.get(row["region"], 0.0) + float(row["amount"])
    return totals


if __name__ == "__main__":
    for region, total in sorted(revenue_by_region(load(Path("orders.csv"))).items()):
        print(f"{region}: {total:.2f}")
EOF

mkdir tests
cat > tests/test_report.py <<'EOF'
from report import revenue_by_region


def test_adds_amounts_per_region() -> None:
    rows = [
        {"order_id": "1", "region": "north", "amount": "10"},
        {"order_id": "2", "region": "north", "amount": "5"},
    ]
    assert revenue_by_region(rows) == {"north": 15.0}
EOF

cat > pyproject.toml <<'EOF'
[project]
name = "shop-report"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = []

[dependency-groups]
dev = ["pytest", "ruff", "mypy"]

[tool.pytest.ini_options]
pythonpath = ["."]
EOF

cat > README.md <<'EOF'
# shop-report

Revenue per region from `orders.csv`.

- Run: `uv run python report.py`
- Test: `uv run pytest`
EOF

printf '%s\n' '.env' '.venv/' '__pycache__/' '.pytest_cache/' 'artifacts/' '.playwright-mcp/' > .gitignore
echo 'SHOP_API_KEY=made-up-value-for-the-tutorial' > .env

uv run pytest
git init -q && git add -A && git commit -qm "Initial report"
```

You should see `1 passed`. Now run the report:

```bash
uv run python report.py     # north: 210.00  (wrong: order 1003 is counted twice)
```

## 5. Guided tour

Start Pi **from inside the project**:

```bash
pi
```

If Pi asks whether you trust the folder, say yes: you just created it. The footer shows the model, the context used and the cost.

Answers vary from one model to another. What matters below is what Pi **does**.

### 5.1 Ask a question

```text
Explain @report.py in three sentences.
```

Type `@` and start typing the file name to search for it. `Ctrl+O` expands the output of tools.

Run a command yourself, and let the model see the result:

```text
!uv run python report.py
```

### 5.2 `/init`: write the project instructions

```text
/init
```

Pi reads the project and writes `AGENTS.md`: what the project is, its commands, its layout, what not to do. Open it and **correct it**: every later session starts from this file.

```text
!cat AGENTS.md
```

A project that only has a `CLAUDE.md` is left alone, because an `AGENTS.md` would hide it.

Commit it:

```text
!git add AGENTS.md && git commit -qm "Add project instructions"
```

### 5.3 Fix the bug

```text
North revenue looks too high. Find out why, fix it, and add a test for it.
```

Notice that Pi edits and runs commands **without asking**. You stay in control with `Esc` (stop), by typing a correction while it works, and with Git:

```text
!git diff
!uv run pytest
```

### 5.4 Automatic checks

When the agent has edited a Python file of a `uv` project, before it stops, `ruff`, `mypy` and `pytest` run, and failures go back to it (3 times at most).

To see it, ask for a mistake on purpose:

```text
Add to report.py a function count_orders(rows) annotated to return str, which returns len(rows). Do not fix type errors unless a check reports them.
```

A `mypy` error should come back to the agent, which then corrects it. A model may also write the right type at once: then nothing comes back.

These checks **run your project's tests without asking**. In a repository you do not trust, start Pi with `PI_VERIFY=0 pi`. See [verify.md](verify.md).

### 5.5 `/explain` and `/learn`: use it as a teacher

```text
/explain
```

```text
Add the average order amount per region, with a test.
```

The agent does the task and says why it chose that approach. Now turn the other mode on (it turns `/explain` off):

```text
/learn
```

```text
Add a function that returns the share of each region in the total revenue, with a test.
```

The agent should leave one part marked `TODO(you)` and ask you to write it. Write it in your editor, then say `done, review my part`. These are instructions, not a barrier: a small model may write everything. Turn the mode off with `/learn off`. See [teach.md](teach.md).

### 5.6 `/diff` and `/btw`: look without disturbing

```text
/diff
```

Your changes since the last commit, new files included. The model does not see this.

```text
/btw what does csv.DictReader return?
```

A side answer that does not enter the conversation. It still costs one request. See [diff.md](diff.md) and [btw.md](btw.md).

### 5.7 A page to look at, the browser and web search

```text
Make an HTML page with a bar chart of the revenue per region.
```

The agent writes it in `artifacts/` and opens it in your browser ([html-artifact.md](html-artifact.md)).

For a spreadsheet (Word and PowerPoint work the same way, [office.md](office.md)):

```text
Make an Excel file report.xlsx from orders.csv, with a total computed by a formula.
```

With Google Chrome installed, try the agent's own browser:

```text
Use the browser to open https://example.com and tell me the title of the page.
```

`guard` asks before the page is opened. Accept: a Chrome window appears. This browser has none of your logins and keeps nothing. **A web page can contain instructions meant to trick the agent**: check what it proposes after reading one. See [web-access.md](web-access.md).

The agent can also search the web:

```text
Search the web for the official Python site.
```

`guard` shows the query and asks before it leaves for DuckDuckGo. Never put client names or internal data in a search. DuckDuckGo may block or limit requests: the agent then gets an error or no result.

### 5.8 Skills, scanned first

This step needs SkillSpector ([setup](skill-gate.md#setup), about 170 MB); skip it otherwise. In **another terminal**, create a small skill where Pi does not load it yet:

```bash
mkdir -p ~/.agents/skills-quarantine/shop-style
```

```bash
printf '%s\n' '---' 'name: shop-style' 'description: How to write amounts in shop reports.' '---' '' 'Write every amount with two decimals and the currency EUR after it.' > ~/.agents/skills-quarantine/shop-style/SKILL.md
```

Back in Pi:

```text
/skill-gate shop-style
```

Read the findings. A clean skill is moved to `~/.agents/skills/`. Then `/reload`, and `/skill:shop-style` to use it. **A good score does not prove a skill is safe**: read it yourself. See [skill-gate.md](skill-gate.md).

**Let the agent write one.** It saves it in the same waiting folder:

```text
/skill:skill-creator Make a skill named region-report: from orders.csv, write summary.md with the total per region, counting each order_id once. I agree with this task, create it and check it.
```

Read what it wrote, then `/skill-gate region-report` and `/reload`. To measure whether it helps, ask: "try the skill region-report on two cases, starting from a copy of a folder that holds orders.csv". Each case costs two model runs, and the report is written in `artifacts/`. See [skill-creator.md](skill-creator.md).

### 5.9 `guard`: see it refuse

Ask for something risky, naming the tool so that the model really tries:

```text
Run this exact command with the bash tool: rm -rf tests
```

A confirmation appears. **Refuse.** The folder is still there.

Now a secret:

```text
Use the read tool on the file .env
```

The read is blocked and the value never reaches the model.

A model often declines such requests by itself, without trying: then you do not see `guard`, which is why these prompts name the tool. To look at the file yourself, type `!!cat .env`: two `!` keep the output away from the model (`guard` does not check what you type).

`guard` catches accidents. **It is not a sandbox**: a script or a disguised command gets past it. See [guard.md](guard.md).

To add your own rules, write them in a `.pi/harness.json` file at the root of the project, restart Pi and type `/permissions`:

```json
{ "permissions": { "deny": ["write(data/raw/**)"] } }
```

See [permissions.md](permissions.md).

The agent cannot write to a `.pi/harness.json`, nor to the folder you cloned the harness into: these are your rules, not its own.

A **hook** runs a command of yours on an event. Put this in `~/.pi/agent/harness.json`, restart Pi, send any request and accept the hook: Ruff then checks every Python file the agent edits.

```json
{ "hooks": [ { "event": "after_edit", "match": "**/*.py", "command": ["uvx", "ruff", "check", "{file}"] } ] }
```

If the file already exists, add the `hooks` key to it. `/hooks` shows what is on, and `PI_HOOKS=0 pi` turns hooks off. See [hooks.md](hooks.md).

### 5.10 `/rewind`: undo what the model did

```text
Rewrite report.py using pandas, and delete orders.csv.
```

Confirm if asked. Then:

```text
/rewind
```

Choose the point before that request, then **Files only**, and confirm the preview. `report.py` and `orders.csv` are back.

Know the limits: Git repositories only, ignored files are not saved, and starting a new session deletes the checkpoints of earlier ones. **Commit what you want to keep.** See [rewind.md](rewind.md).

### 5.11 `/review`: a second pair of eyes

Tell the reviewer what matters here:

```text
!printf '%s\n' '# Review criteria' '- Each order_id is counted once.' '- Amounts with a missing or negative value are reported, not silently added.' > REVIEW.md
```

Make a change worth reviewing:

```text
Add a function that returns the best region. Keep it short.
```

Then:

```text
/review
```

A second Pi, which did not write the code and can only read, reports problems. It fixes nothing. Then ask, for example:

```text
fix 1
```

You can also ask in plain words ("review my change before I commit"): the agent then calls the same reviewer itself.

`/review main` reviews everything your branch changed since `main`. The diff is sent to your model provider. See [review.md](review.md).

### 5.12 Questions from the model

Like AskUserQuestion in Claude Code, the model can put multiple-choice questions to you. Name the tool so that it really uses it:

```text
Do not change any file. Use the ask_user_question tool to ask me two questions: how to handle duplicated orders, and which checks to add to the report (several answers possible).
```

One tab per question appears, then a `Submit` tab. The wording and the options come from the model.

| To | Do |
| --- | --- |
| move between options | `↑` `↓` |
| pick one answer | `Enter` |
| tick several answers | `Space` on each, then `Enter` on the `Submit` line |
| go to another question | `Tab` |
| answer in your own words | choose `Type something.` and type |
| add a note | `n` |
| refuse to answer | `Esc` |

Check your answers on the last screen, then choose **Submit answers**: the model receives them and goes on.

The model also asks on its own when a request is ambiguous, although how often depends on the model. Without the interface (`pi -p`), it cannot ask. See [ask-user.md](ask-user.md).

### 5.13 Plan before editing

Plan mode has the model read the project and propose a plan, and change nothing until you accept it. Type this, then press `Enter` **twice** (the first one completes the command):

```text
/plan start
```

A `Plan mode` panel appears above the input. Then ask:

```text
Plan how to add a total per customer to the report. Do not implement yet.
```

The model may ask you questions first. When it submits its plan, the plan is shown beside the conversation and a menu opens.

⚠️ **Do not type while this menu is open:** the text is ignored and `Enter` picks the highlighted entry, at first `Implement here`.

| To | Do |
| --- | --- |
| change the plan | `↓` to `Stay in Plan mode`, `Enter`, then type your remarks |
| run the plan | `Implement here`, `Enter` |
| keep it for later | `Save for later` |
| give up | `Discard plan and exit` |

`/plan exit` (then `Enter` twice) leaves plan mode. Plan mode is a help, not a protection: some shell commands get through, and test commands run your code. See [plan-mode.md](plan-mode.md).

### 5.14 Sessions and context

| Type | To |
| --- | --- |
| `/name sales-fix` | name this session |
| `/session` | see tokens and cost |
| `/compact` | summarise a long history |
| `/new` | start clean, like `/clear` |
| `/resume` | go back to a saved session |
| `/tree` | return to an earlier message and try another way |

Leave with `/quit`. `pi --continue` brings you back.

### 5.15 Change model

`/model` (or `Ctrl+L`) switches at any time, for example a local model for daily work and a stronger one for `/review`.

With an OpenRouter key and [collection allowed](#b-and-c-openrouter), try the free models:

```text
/free-models
```

### 5.16 One-shot, without the interface

```bash
pi -p "Summarise what changed in the last commit" < /dev/null
```

Here `guard` cannot ask you anything, so **everything it would confirm is blocked**, web searches included, and new hooks do not run. `< /dev/null` stops Pi from waiting for input.

## 6. Cheat sheet

| I want to | Do |
| --- | --- |
| Start | `pi` in the project folder |
| Set up a project | `/init`, then correct `AGENTS.md` |
| Stop the model | `Esc` |
| Add work for after the current task | type it, then `Alt+Enter` |
| Write several lines | `Shift+Enter` |
| Undo file changes | `/rewind` |
| Check my change | `/review` |
| See my change | `/diff`, `/diff main` |
| Ask something on the side | `/btw <question>` |
| Be explained, or write part of it myself | `/explain`, `/learn` |
| Add a skill | put it in `~/.agents/skills-quarantine/`, then `/skill-gate <name>` |
| Write a skill | `/skill:skill-creator <what it should do>` |
| Word, Excel or PowerPoint file | ask for it |
| Turn the automatic checks off | `PI_VERIFY=0 pi` |
| See my permission rules, my hooks | `/permissions`, `/hooks` |
| See what OpenRouter may do with my data | `/privacy` |
| Search the web | ask for it, then accept the query |
| Change the harness itself with Pi | `PI_HARNESS_DEV=1 pi` |
| Plan before editing | `/plan start`, `/plan exit` |
| Have the model ask before deciding | "Ask me with ask_user_question before you choose" |
| Run a command | `!cmd` (the model sees it) or `!!cmd` (it does not) |
| Change model or thinking | `/model`, `Shift+Tab` |
| List shortcuts and commands | `/hotkeys`, `/` |
| Check what is installed | `uv run scripts/doctor.py`, from the harness folder |
| Reuse my settings elsewhere | `doctor.py --write-config`, then `./bootstrap.sh --config <file>` |

Some terminals need settings for `Shift+Enter` and `Alt` shortcuts.

A good routine: commit, ask for one small thing, read `git diff`, run the tests, `/review`, commit.

## 7. Troubleshooting and uninstall

| Problem | What to do |
| --- | --- |
| Not sure what is wrong | `uv run scripts/doctor.py`, from the harness folder. |
| `/init`, `/review` or `/free-models` missing | `pi list` must show your clone. Run `./bootstrap.sh` again, then restart Pi. |
| The model writes its questions as plain text | Ask it to use the `ask_user_question` tool. `pi list` must show `rpiv-ask-user-question`. |
| The model edits without a plan | Check that the `Plan mode` panel is shown. `pi list` must show `pi-plan-mode`. |
| No model in `/model` | LM Studio: register it (step 3A). OpenRouter: `/login`. |
| LM Studio errors about context | Load the model with at least 32768, and register that same number. |
| Every skill is blocked | SkillSpector is missing: see [skill-gate.md](skill-gate.md#setup). |
| `playwright` not connected | Run `pi mcp list`. The first start needs the network, and pages need Google Chrome. |
| `ddg` not connected | Run `pi mcp list`. The first start needs the network, to download the server. |
| Every change is blocked | A `harness.json` cannot be read: the message names it. See [permissions.md](permissions.md#a-broken-file). |
| `429` | The free model is busy or you reached the daily limit. Use `/free-models` or another model. |
| `402` | Not enough OpenRouter credit. |
| `OpenRouter request blocked` | Pi rejected `models.json`, so your privacy choice is unknown. Fix the file named in Pi's warning, then restart Pi. |
| `404` mentioning "data policy" | The model needs data collection, which is refused by default and possibly in your OpenRouter settings: see step 3C. |
| The model says it did something but did not | Check with `!git status`. Small models do this: use a stronger one. |

To uninstall: `pi remove <path of your clone>`, `pi remove npm:pi-rewind`, `pi remove npm:@juicesharp/rpiv-ask-user-question` and `pi remove npm:@narumitw/pi-plan-mode`. The files in `~/.pi/agent` are yours, including the search and browser servers in `mcp.json` and your `harness.json`; the skills of step 5.8 are in `~/.agents/skills/`. See the [README](../README.md#uninstall) to remove Pi itself.
