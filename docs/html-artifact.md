# The html-artifact skill

Ask for a page, a chart or a report to look at: the agent writes `artifacts/<name>.html` in your project and opens it in your browser. Ours, in `skills/html-artifact/`.

- The skill asks for a page that works without the network and holds no secret. **These are instructions to the model, not a check**: read a page before you share it.
- `artifacts/` is in your project: add it to `.gitignore` if you do not want it in Git.
- Opening uses `open` (macOS), `xdg-open` (Linux), `wslview` (WSL, from the `wslu` package) or `rundll32` (Windows). If it fails, open the file yourself.

Tried on macOS with the local model: the page opened. It first looked for the opening script in the wrong folder; the skill says more now. **Opening has not been tried on Windows, Linux or WSL**: only the command chosen for each is tested.
