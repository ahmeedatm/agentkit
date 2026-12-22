#!/usr/bin/env python3
"""Optional private configuration folder: $AGENTKIT_CONFIG, otherwise ~/.config/agentkit.

Private rules: rules/<name>.md (replaces the common rule of the same name), rules/personal/*.md (added in personal
context only), rules/channel/<channel>.md (replaces the channel
rule). Missing folder, file in place of the folder, unreadable file: silently ignored.
Python 3.9, standard library only.
"""
import json
import os
from pathlib import Path

NAME = "agentkit"
WORK_HOSTS_FILE = "work-hosts"


def _home_dir(home=None):
    return Path(home) if home is not None else Path(os.path.expanduser("~"))


def _path(raw, home=None):
    text = str(raw)
    if text == "~":
        return _home_dir(home)
    if text.startswith("~/"):
        return _home_dir(home) / text[2:]
    return Path(text)


def folder(env=None, home=None):
    """Private folder: $AGENTKIT_CONFIG if non-empty, otherwise ~/.config/agentkit."""
    env = os.environ if env is None else env
    raw = (env.get("AGENTKIT_CONFIG") or "").strip()
    if raw:
        return _path(raw, home)
    return _home_dir(home) / ".config" / NAME


def read_text_file(path):
    """Text of a readable file, otherwise None (missing, folder, permissions, encoding)."""
    try:
        with open(str(path), encoding="utf-8-sig", newline="") as f:
            return f.read()
    except (OSError, UnicodeError):
        return None


def read_json(path):
    """JSON content of a readable file, otherwise None (missing, unreadable, broken JSON)."""
    text = read_text_file(path)
    if text is None:
        return None
    try:
        return json.loads(text)
    except ValueError:
        return None


def rules_files(private_folder, sub_dir=""):
    """[(name, path)] of the .md rules of a folder of <private>/rules, sorted by name. Unreadable: []."""
    base = Path(private_folder) / "rules"
    if sub_dir:
        base = base / sub_dir
    try:
        paths = sorted(base.glob("*.md"))
        return [(p.name, p) for p in paths if p.is_file()]
    except OSError:
        return []


def useful_lines(text):
    """Useful folders or hosts of a configuration file: non-empty lines, comments excluded."""
    return [l.strip() for l in (text or "").splitlines() if l.strip() and not l.lstrip().startswith("#")]


def work_hosts(private_folder, env=None, home=None):
    """Hosts of the work context read from <private>/work-hosts (one line per host). Unreadable: []."""
    text = read_text_file(Path(private_folder) / WORK_HOSTS_FILE)
    return useful_lines(text)
