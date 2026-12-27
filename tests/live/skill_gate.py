#!/usr/bin/env python3
"""The three sample skills through /skill-gate with the real SkillSpector, inside the real Pi.

Run by hand: PI_SKILLSPECTOR=<path to skillspector> uv run python tests/live/skill_gate.py
No model is called. Everything happens in a temporary HOME.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "integration"))
from openrouter_privacy import install_package  # noqa: E402
from skill_gate import session  # noqa: E402

# name: (expected words in what Pi shows, installed afterwards)
EXPECTED = {
    "tidy-changelog": ("approved (score 0)", True),
    # A middle score needs an answer, which this script does not give.
    "clean-build": ("Activate the skill", False),
    "suspicious": ("suspicious blocked: score", False),
}


def main() -> None:
    scanner = os.environ.get("PI_SKILLSPECTOR") or shutil.which("skillspector")
    assert scanner, "set PI_SKILLSPECTOR or put skillspector on PATH"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        base = Path(tmp).resolve()
        agent, work = base / "agent", base / "work"
        agent.mkdir()
        work.mkdir()
        model = {"id": "fake", "contextWindow": 32000, "maxTokens": 2000}
        provider = {"baseUrl": "http://127.0.0.1:9/v1", "api": "openai-completions"}
        providers = {"fake": {**provider, "apiKey": "x", "models": [model]}}
        (agent / "models.json").write_text(json.dumps({"providers": providers}))
        env = {k: v for k, v in os.environ.items() if not k.startswith("PI_")}
        env.update(HOME=str(base), USERPROFILE=str(base), PI_CODING_AGENT_DIR=str(agent))
        env.update(PI_OFFLINE="1", PI_SKILLSPECTOR=scanner)
        install_package(base, env)

        for name, (words, installed) in EXPECTED.items():
            waiting = base / ".agents" / "skills-quarantine" / name
            shutil.copytree(ROOT / "tests" / "fixtures" / "skills" / name, waiting)
            output = session(env, work, [f"/skill-gate {name}"])
            assert words in output, f"{name}: {output[-1500:]}"
            assert (base / ".agents" / "skills" / name).is_dir() is installed, name
            print(f"{name}: {'activated' if installed else 'kept out'}")


if __name__ == "__main__":
    main()
