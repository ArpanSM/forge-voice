#!/usr/bin/env python3
"""Check relative Markdown links and local file references in the public docs."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
SKIP_PREFIXES = ("http://", "https://", "mailto:", "#")


def _targets(text: str) -> list[str]:
    return [match.group(1).split("#", 1)[0] for match in LINK_RE.finditer(text)]


def main() -> int:
    files = [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]
    missing: list[str] = []
    for path in files:
        if not path.is_file():
            missing.append(f"{path.relative_to(ROOT)} (missing file)")
            continue
        text = path.read_text(encoding="utf-8")
        for target in _targets(text):
            if not target or target.startswith(SKIP_PREFIXES):
                continue
            candidate = (path.parent / target).resolve()
            try:
                candidate.relative_to(ROOT.resolve())
            except ValueError:
                missing.append(f"{path.relative_to(ROOT)} -> {target} (outside repo)")
                continue
            if not candidate.exists():
                missing.append(f"{path.relative_to(ROOT)} -> {target}")
    if missing:
        print("Broken relative links:")
        for item in missing:
            print(f"  {item}")
        return 1
    print(f"checked {len(files)} Markdown files; all relative links resolve")
    return 0


if __name__ == "__main__":
    sys.exit(main())
