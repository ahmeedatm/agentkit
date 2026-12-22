#!/usr/bin/env python3
"""Regenerates the "Need | Skill" table (skill routes of routes.json) between two markers.
Usage: routes.py [--catalog routes.json] [--check] FILE"""
import argparse
import json
import sys
from pathlib import Path

START, END = "<!-- routes:start -->", "<!-- routes:end -->"
CATALOG = Path(__file__).resolve().parent.parent / "routes.json"   # the plugin's routes.json (scripts/ -> root)


def table(catalog: Path) -> str:
    entries = json.loads(catalog.read_text(encoding="utf-8"))
    lines = ["| Need | Skill |", "|--------|-------|"]
    for e in entries:
        if e.get("type") == "skill" and e.get("target"):
            lines.append(f"| {e['when'].replace('|', chr(92) + '|')} | `{e['target']}` |")
    return "\n".join(lines)


def render(catalog: Path, target: Path) -> str:
    text = target.read_text(encoding="utf-8")
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise ValueError(f"markers {START} / {END} missing or misplaced in {target}")
    before, remainder = text.split(START)
    _, after = remainder.split(END)
    return f"{before}{START}\n{table(catalog)}\n{END}{after}"


def write(catalog: Path, target: Path) -> None:
    target.write_text(render(catalog, target), encoding="utf-8")


def is_current(catalog: Path, target: Path) -> bool:
    return render(catalog, target) == target.read_text(encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("file", type=Path)
    ap.add_argument("--catalog", type=Path, default=CATALOG)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.check:
            if is_current(a.catalog, a.file):
                return 0
            print(f"stale table in {a.file}: run routes.py again", file=sys.stderr)
            return 1
        write(a.catalog, a.file)
    except (OSError, ValueError) as e:
        print(f"routes.py: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
