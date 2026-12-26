#!/usr/bin/env python3
"""`/rewind` (pi-rewind, pinned) inside the real Pi, on a throwaway Git repository.

A fake model changes, deletes and creates files; the rewind must bring every file back,
checked by checksum. Needs the network once, to fetch the pinned package from npm.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "integration"))
from guard import SCRIPT, Model  # noqa: E402
from openrouter_privacy import install_package, pi_command  # noqa: E402

CHANGE = (
    "echo changed > tracked.txt && unlink doomed.txt && echo new > created.txt"
    " && echo changed > untracked.txt && mkdir -p sub && echo new > sub/created.txt"
)


def pinned() -> str:
    text = (ROOT / "bootstrap.sh").read_text(encoding="utf-8")
    found = re.search(r'^REWIND_SOURCE="(npm:pi-rewind@[\d.]+)"$', text, re.MULTILINE)
    assert found, "bootstrap.sh does not pin pi-rewind"
    return found.group(1)


def checksums(repo: Path) -> dict[str, str]:
    return {
        path.relative_to(repo).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(repo.rglob("*"))
        if path.is_file() and ".git" not in path.relative_to(repo).parts
    }


def git(repo: Path, *args: str) -> str:
    command = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args]
    return subprocess.run(
        command, cwd=repo, check=True, capture_output=True, text=True, timeout=60
    ).stdout


def session(env: dict[str, str], repo: Path) -> tuple[dict[str, str], list[str]]:
    """Change files, then `/rewind` to the session start. Return the state in between."""
    args = pi_command("--mode", "rpc", "--model", "fake/fake")
    process = subprocess.Popen(
        args, cwd=repo, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
        encoding="utf-8",
    )  # fmt: skip
    assert process.stdin
    assert process.stdout
    watchdog = threading.Timer(120, process.kill)
    watchdog.start()

    def send(message: dict[str, Any]) -> None:
        assert process.stdin
        process.stdin.write(json.dumps(message) + "\n")
        process.stdin.flush()

    changed: dict[str, str] = {}
    notices: list[str] = []
    try:
        send({"type": "prompt", "message": "go"})
        for line in process.stdout:
            record: dict[str, Any] = json.loads(line)
            kind = record.get("type")
            assert kind != "extension_error", record
            if kind == "agent_settled" and not changed:
                changed = checksums(repo)
                send({"type": "prompt", "message": "/rewind"})
            if kind != "extension_ui_request":
                continue
            reply = {"type": "extension_ui_response", "id": record["id"]}
            if record["method"] == "select" and record["title"] == "Restore mode:":
                send({**reply, "value": "Files only (keep conversation)"})
            elif record["method"] == "select":
                start = [o for o in record["options"] if o.endswith("Session start")]
                assert len(start) == 1, record["options"]
                send({**reply, "value": start[0]})
            elif record["method"] == "confirm":
                send({**reply, "confirmed": True})
            elif record["method"] == "notify":
                notices.append(record["message"])
                if record["message"].startswith(("Rewound", "Restore", "Rewind")):
                    break
    finally:
        watchdog.cancel()
        process.kill()
        process.wait()
    return changed, notices


def refs(repo: Path) -> list[str]:
    return git(repo, "for-each-ref", "--format=%(refname)", "refs/pi-checkpoints").split()


def check(base: Path, port: int) -> None:
    agent, repo = base / "agent", base / "repo"
    agent.mkdir()
    repo.mkdir()
    model = {"id": "fake", "contextWindow": 32000, "maxTokens": 2000}
    provider = {"baseUrl": f"http://127.0.0.1:{port}/v1", "api": "openai-completions"}
    providers = {"fake": {**provider, "apiKey": "x", "models": [model]}}
    (agent / "models.json").write_text(json.dumps({"providers": providers}))
    env = {k: v for k, v in os.environ.items() if not k.startswith("PI_")}
    env.update(HOME=str(base), USERPROFILE=str(base), PI_CODING_AGENT_DIR=str(agent))
    install_package(base, env)
    subprocess.run(
        pi_command("install", pinned()),
        env=env, stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=180,
    )  # fmt: skip
    env.update(PI_OFFLINE="1")

    git(repo, "init", "-q")
    files = {"tracked.txt": "one\n", "doomed.txt": "two\n", ".gitignore": "ignored.txt\n"}
    for name, text in files.items():
        (repo / name).write_text(text, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "start")
    (repo / "untracked.txt").write_text("three\n", encoding="utf-8")
    before, head = checksums(repo), git(repo, "rev-parse", "HEAD")
    status = git(repo, "status", "--porcelain")

    SCRIPT[:] = [("bash", {"command": CHANGE})]
    changed, notices = session(env, repo)
    assert changed != before, changed
    assert "created.txt" in changed, changed
    assert "doomed.txt" not in changed, changed
    assert checksums(repo) == before, (notices, checksums(repo))
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain") == status
    assert refs(repo), "no checkpoint was kept in the repository"

    # Known limit, relied on by the docs: a new session drops the older sessions' checkpoints.
    older = set(refs(repo))
    subprocess.run(
        pi_command("--model", "fake/fake", "-p", "hello"),
        cwd=repo, env=env, stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=90,
    )  # fmt: skip
    assert not older & set(refs(repo)), "older checkpoints survive: update docs/rewind.md"


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            check(Path(tmp).resolve(), server.server_port)
    finally:
        server.shutdown()
    print("rewind: every file came back after change, delete and create")


if __name__ == "__main__":
    main()
