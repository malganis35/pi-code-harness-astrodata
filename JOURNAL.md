# Project journal

For project managers and business readers. One row per change, in plain words. Look up a row's technical details with `git log --grep "J-012"`.

| ID | Date | Step | What changed (plain words) | Why it matters | How it was checked | Status |
|----|------|------|----------------------------|----------------|--------------------|--------|
| J-001 | 2026-12-25 | 1.1 | Created the project folder with its plan, rules, license and the findings from testing Pi. Nothing runs yet. | Everyone now has one place that says what we are building, what was verified and what is still unknown. | Read through; there is no program to run yet. | Done |
| J-002 | 2026-12-25 | 1.1 | Added one command that runs every quality check: code style, tests, broken links, leaked passwords, and the journal rule. It refuses a commit that has no journal entry. | Mistakes and secrets are caught before they reach the shared project, and the same checks will run online. | All checks passed. Then we broke things on purpose (badly formatted files, commits with no journal entry, a fake password) and each one was refused. | Done |
| J-003 | 2026-12-25 | 1.1 | Added a safe way to use the paid-model key: it stays in the computer's password store and is handed to one command at a time, never shown or saved in a file. | The key cannot end up in the shared project or in a conversation by accident. | Automatic tests confirm the key reaches the command and is never printed; the real key was used once to confirm the setup works, without displaying it. | Done |
