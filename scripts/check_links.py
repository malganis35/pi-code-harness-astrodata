#!/usr/bin/env python3
"""Check relative links and anchors in tracked Markdown files. External links are not fetched."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

GIT = shutil.which("git") or "git"
FENCE_RE = re.compile(r"^\s*(```|~~~)")
HEADING_RE = re.compile(r"^#{1,6}\s+(.*?)\s*#*\s*$")
LINK_RE = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")
SCHEME_RE = re.compile(r"^([a-zA-Z][a-zA-Z0-9+.-]*:|//)")


def slugify(heading: str) -> str:
    text = heading.strip().lower().replace("`", "")
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def _prose_lines(text: str) -> list[str]:
    """Lines outside fenced code blocks."""
    out: list[str] = []
    fenced = False
    for line in text.splitlines():
        if FENCE_RE.match(line):
            fenced = not fenced
            continue
        if not fenced:
            out.append(line)
    return out


def anchors(text: str) -> set[str]:
    seen: dict[str, int] = {}
    result: set[str] = set()
    for line in _prose_lines(text):
        match = HEADING_RE.match(line)
        if not match:
            continue
        slug = slugify(match.group(1))
        count = seen.get(slug, 0)
        result.add(slug if count == 0 else f"{slug}-{count}")
        seen[slug] = count + 1
    return result


def check_files(root: Path, files: list[Path]) -> list[str]:
    problems: list[str] = []
    anchor_cache: dict[Path, set[str]] = {}

    def anchors_of(path: Path) -> set[str]:
        if path not in anchor_cache:
            anchor_cache[path] = anchors(path.read_text(encoding="utf-8"))
        return anchor_cache[path]

    for file in files:
        rel = file.relative_to(root)
        for line in _prose_lines(file.read_text(encoding="utf-8")):
            for match in LINK_RE.finditer(INLINE_CODE_RE.sub("", line)):
                href = match.group(1)
                if SCHEME_RE.match(href):
                    continue
                path_part, _, fragment = href.partition("#")
                target = file if not path_part else (file.parent / path_part).resolve()
                if not target.exists():
                    problems.append(f"{rel}: broken link '{href}' (no such file)")
                elif (
                    fragment
                    and target.suffix == ".md"
                    and fragment.lower() not in anchors_of(target)
                ):
                    problems.append(f"{rel}: broken anchor '#{fragment}' in '{href}'")
    return problems


def tracked_markdown(root: Path) -> list[Path]:
    out = subprocess.run(  # noqa: S603
        [GIT, "ls-files", "--cached", "--others", "--exclude-standard", "*.md"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [root / line for line in out.splitlines() if (root / line).is_file()]


def main() -> int:
    root = Path.cwd()
    problems = check_files(root, tracked_markdown(root))
    for problem in problems:
        print(f"links: {problem}", file=sys.stderr)
    if not problems:
        print("links: OK")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
