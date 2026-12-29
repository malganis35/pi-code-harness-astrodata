"""Tests for doctor.py: a temporary HOME, fake tools and a fake LM Studio."""

from __future__ import annotations

import json
import re
import sys
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import doctor
import pytest

ROOT = Path(__file__).resolve().parents[2]
HIDDEN = "do-not-show-this"


@pytest.fixture
def agent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name in (*doctor.SETTINGS, *doctor.KEYS):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setattr(doctor, "version_of", lambda name: "1.0")
    monkeypatch.setattr(doctor, "loaded_models", lambda: {"q/two": 2000})
    path = tmp_path / ".pi" / "agent"
    path.mkdir(parents=True)
    return path


def put(path: Path, data: object) -> None:
    path.write_text(json.dumps(data), encoding="utf-8")


def configure(agent: Path, *packages: object) -> None:
    put(agent / "settings.json", {"packages": list(packages)})
    put(agent / "mcp.json", {"mcpServers": {"ddg": {"env": {"TOKEN": HIDDEN}}}})
    models = [
        {"id": "q/one", "contextWindow": 500},
        {"id": "q/two", "contextWindow": 1000, "maxTokens": 100},
    ]
    put(
        agent / "models.json",
        {
            "providers": {
                "lmstudio": {
                    "baseUrl": "http://localhost:1234/v1",
                    "apiKey": HIDDEN,
                    "models": models,
                },
                "lmstudio-remote": {
                    "baseUrl": f"http://me:{HIDDEN}@other:1234/v1?k={HIDDEN}",
                    "models": [{"id": "r", "contextWindow": 9}],
                },
                "openrouter": {"compat": {"openRouterRouting": {"data_collection": "deny"}}},
            }
        },
    )


def test_report_and_config_hold_no_secret(
    agent: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    configure(agent, "npm:one", {"source": f"git:https://u:{HIDDEN}@host/x@v1"})
    (agent / "auth.json").write_text(HIDDEN)
    monkeypatch.setenv("OPENROUTER_API_KEY", HIDDEN)
    monkeypatch.setenv("PI_LMSTUDIO_BASE_URL", f"http://me:{HIDDEN}@host/v1")
    target = agent.parent.parent / ".dotfiles" / ".picode.config"
    assert doctor.main(["--write-config"]) == 1
    out = capsys.readouterr().out
    written = target.read_text(encoding="utf-8")
    assert HIDDEN not in out + written
    assert "\u2705 OPENROUTER_API_KEY: present" in out
    assert "PI_LMSTUDIO_MODEL=q/two\n" in written
    assert "PI_LMSTUDIO_CONTEXT=1000\n" in written
    assert "PI_LMSTUDIO_REMOTE_BASE_URL=http://other:1234/v1\n" in written
    assert "PI_OPENROUTER_DATA_COLLECTION=deny\n" in written
    assert "# PI_HARNESS_RTK=1\n" in written


def test_config_keys_are_those_the_bootstrap_accepts(agent: Path) -> None:
    configure(agent)
    (agent / "rtk-rewrite").touch()
    text = doctor.config_text(doctor.inspect())
    script = (ROOT / "bootstrap.sh").read_text(encoding="utf-8")
    for key in re.findall(r"^([A-Z_]+)=", text, re.MULTILINE):
        assert re.search(rf"\b{key}\b.*(\||\) ;;)", script), key


def test_existing_file_is_kept_unless_forced(agent: Path, tmp_path: Path) -> None:
    target = tmp_path / "mine"
    target.write_text("keep")
    assert doctor.main(["--write-config", str(target)]) == 1
    assert target.read_text() == "keep"
    assert doctor.main(["--write-config", str(target), "--force"]) == 1
    assert target.read_text().startswith("#")


def test_empty_machine(
    agent: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(doctor, "version_of", lambda name: None)
    monkeypatch.setattr(doctor, "loaded_models", lambda: None)
    assert doctor.main([]) == 1
    out = capsys.readouterr().out
    assert "not answering" in out
    assert "uv is not installed" in out
    assert "\u274c the harness is not installed" in out
    assert "\u274c uv" in out
    assert "not found (optional)" in out
    assert "Summary: 5 actions needed, 0 warnings" in out
    assert not (agent.parent.parent / ".dotfiles").exists()
    monkeypatch.setattr(doctor, "loaded_models", dict)
    assert "no model loaded" in doctor.report(doctor.inspect())


def state(**changes: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "tools": dict.fromkeys(doctor.TOOLS, "1"),
        "packages": ["/x/pi-code-harness"],
        "extensions": [],
        "rtk_marker": False,
        "providers": {},
        "loaded": None,
        "problems": [],
    }
    return {**base, **changes}


def test_alerts() -> None:
    def text(**changes: Any) -> str:
        return "\n".join(f"{a}: {b}" for a, b in doctor.alerts(state(**changes)))

    declared = {"lmstudio": {"models": [{"id": "m", "contextWindow": 100}]}}
    assert "error: extensions/rtk.ts" in text(extensions=["rtk.ts"])
    assert "warn: rtk is installed" in text()
    assert "not answering" in text(providers=declared)
    assert "rtk is not installed" in text(
        rtk_marker=True, tools={**dict.fromkeys(doctor.TOOLS, "1"), "rtk": None}
    )
    assert "harness that does it" in text(rtk_marker=True, packages=[])
    assert "error: m: Pi counts on" in text(providers=declared, loaded={"m": 50})
    assert "warn: m: Pi uses 100 of the 200" in text(providers=declared, loaded={"m": 200})


def test_unreadable_file_is_reported(agent: Path) -> None:
    (agent / "models.json").write_text("{")
    assert ("error", "models.json cannot be read as JSON") in doctor.alerts(doctor.inspect())


def test_values_that_cannot_be_read_back_are_left_out() -> None:
    assert doctor.config_value("a b") == '"a b"'
    assert doctor.config_value('a"b') is None
    assert doctor.config_value("a\nPI_HARNESS_RTK=1") is None


def test_version_of(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("shutil.which", lambda name: None)
    assert doctor.version_of("x") is None
    monkeypatch.setattr("shutil.which", lambda name: sys.executable)
    assert (doctor.version_of("x") or "").startswith("Python")
    monkeypatch.setattr("shutil.which", lambda name: "/does/not/exist")
    assert doctor.version_of("x") == "?"


class Server(BaseHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        pass

    def do_GET(self) -> None:
        self.send_response(200)
        self.end_headers()
        data = [
            {"id": "a", "state": "loaded", "loaded_context_length": 7},
            {"id": "b", "state": "not-loaded"},
        ]
        self.wfile.write(json.dumps({"data": data}).encode())


@pytest.fixture
def url() -> Iterator[str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def test_loaded_models(url: str) -> None:
    assert doctor.loaded_models(url) == {"a": 7}
    assert doctor.loaded_models("http://127.0.0.1:1") is None


def test_marks_fall_back_to_text() -> None:
    assert doctor.marks_for("utf-8") == doctor.ICONS
    for encoding in ("cp1252", "ascii", "no-such-encoding", None):
        assert doctor.marks_for(encoding) == doctor.TEXT_MARKS


def test_a_healthy_machine_succeeds(
    agent: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    put(agent / "settings.json", {"packages": ["/x/pi-code-harness"]})
    (agent / "rtk-rewrite").touch()
    assert doctor.main([]) == 0
    out = capsys.readouterr().out
    assert "\u2705 nothing" in out
    assert "Summary: 0 actions needed, 0 warnings" in out


def test_optional_tool_absent_is_neutral() -> None:
    absent: dict[str, Any] = {"tools": {"chezmoi": None}, "rtk_marker": False}
    assert "\u2796 chezmoi" in doctor.tool_line(absent, "chezmoi", doctor.ICONS)
    assert "[-]  chezmoi" in doctor.tool_line(absent, "chezmoi", doctor.TEXT_MARKS)


def test_the_bootstrap_chezmoi_is_found(agent: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = agent.parent.parent
    for name in ("PI_HARNESS_DATA_DIR", "XDG_DATA_HOME", "LOCALAPPDATA"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(doctor, "version_of", lambda n: None if n == "chezmoi" else "1.0")
    assert doctor.tool_versions()["chezmoi"] is None
    exe = "chezmoi.exe" if sys.platform == "win32" else "chezmoi"
    own = home / ".local" / "share" / "pi-code-harness" / "tools" / "chezmoi-9" / exe
    own.parent.mkdir(parents=True)
    own.touch()
    monkeypatch.setattr(doctor, "version_of", lambda n: "v9" if n == str(own) else None)
    assert doctor.tool_versions()["chezmoi"] == "v9"
    assert "needs you" in doctor.report(doctor.inspect())
