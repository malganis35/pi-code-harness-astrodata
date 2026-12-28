"""The isolated configurations of the benchmark, with a fake Pi: no network, no model."""

from __future__ import annotations

import json
import shlex
import subprocess
import sys
from pathlib import Path

import benchmark
import benchmark_config
import pytest

FAKE = """
import json, os, sys
from pathlib import Path
agent = Path(os.environ.get("PI_CODING_AGENT_DIR", "."))
if "install" in sys.argv:
    with (agent / "installed.txt").open("a") as log:
        log.write(sys.argv[-1] + chr(10))
elif "--version" in sys.argv:
    print("0.0.0")
else:
    installed = agent / "installed.txt"
    seen = {
        "home": os.environ["HOME"],
        "agent": str(agent),
        "installed": installed.read_text() if installed.is_file() else "",
        "instructions": (agent / "AGENTS.md").is_file(),
        "verify": os.environ.get("PI_VERIFY"),
        "ruff_settings": (Path.home() / ".config" / "ruff" / "ruff.toml").is_file(),
        "arguments": sys.argv[1:],
    }
    with Path(sys.argv[1]).open("a") as log:
        log.write(json.dumps(seen) + chr(10))
    message = {"role": "assistant", "content": [], "usage": {}, "stopReason": "stop"}
    print(json.dumps({"type": "message_end", "message": message}))
"""


def test_the_two_configurations_are_isolated(tmp_path: Path) -> None:
    script, seen = tmp_path / "fake.py", tmp_path / "seen.jsonl"
    script.write_text(FAKE, encoding="utf-8")
    out = tmp_path / "out.json"
    agent = shlex.join([sys.executable, str(script), str(seen)])
    benchmark.main(
        ["--model", "lmstudio/x", "--pi", agent, "--out", str(out), "--task", "fix-bug",
         "--config", "bare", "--config", "harness", "--repeat", "2"]
    )  # fmt: skip
    runs = [json.loads(line) for line in seen.read_text(encoding="utf-8").splitlines()]
    assert len(runs) == 4
    assert len({r["agent"] for r in runs}) == 4
    assert len({r["home"] for r in runs}) == 4
    assert str(Path.home()) not in {r["home"] for r in runs}
    harness = [r for r in runs if r["installed"]]
    assert len(harness) == 2
    for run in runs:
        assert run["instructions"] == bool(run["installed"])
        assert "--approve" in run["arguments"]
    for source in benchmark_config.pinned_packages():
        assert source in harness[0]["installed"]
    report = json.loads(out.read_text(encoding="utf-8"))
    assert sorted(t["config"] for t in report["tasks"]) == ["bare"] * 2 + ["harness"] * 2
    assert report["pi"] == "0.0.0"


def test_the_variants_change_only_verify(tmp_path: Path) -> None:
    script, seen = tmp_path / "fake.py", tmp_path / "seen.jsonl"
    script.write_text(FAKE, encoding="utf-8")
    agent = shlex.join([sys.executable, str(script), str(seen)])
    for config in ("harness", "harness-no-verify", "harness-all-rules"):
        benchmark.main(
            ["--model", "lmstudio/x", "--pi", agent, "--task", "fix-bug", "--config", config]
        )
    runs = [json.loads(line) for line in seen.read_text(encoding="utf-8").splitlines()]
    assert [(r["verify"], r["ruff_settings"]) for r in runs] == [
        (None, False),
        ("0", False),
        (None, True),
    ]
    assert all(r["installed"] and r["instructions"] for r in runs)


def test_the_bootstrap_packages_are_found() -> None:
    assert len(benchmark_config.pinned_packages()) == 3


def test_models_json(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PI_OPENROUTER_DATA_COLLECTION", raising=False)
    limits = benchmark_config.Limits()
    router = json.dumps(benchmark_config.models_json("openrouter/a/b", limits))
    assert '"data_collection": "deny"' in router
    local = json.dumps(benchmark_config.models_json("lmstudio/q/w", limits))
    assert '"id": "q/w"' in local
    with pytest.raises(ValueError, match="provider"):
        benchmark_config.models_json("other/x", limits)


def test_an_unknown_provider_stops_the_run(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        benchmark.main(["--model", "other/x", "--config", "bare", "--task", "fix-bug"])
    assert "no settings" in capsys.readouterr().err


def test_the_tools_of_python_tasks_are_downloaded_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(subprocess, "run", lambda c, **_: calls.append(c))
    for name, file in (("python", "pyproject.toml"), ("other", "a.txt")):
        (tmp_path / name / "files").mkdir(parents=True)
        (tmp_path / name / "files" / file).write_text("", encoding="utf-8")
    benchmark_config.warm_cache([tmp_path / "python", tmp_path / "other"], tmp_path / "work")
    assert calls == [["uv", "sync"], ["uvx", "ruff@0.17.8", "--version"]]
