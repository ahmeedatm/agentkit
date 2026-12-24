#!/usr/bin/env python3
"""PreToolUse (Edit, MultiEdit, Write): Claude does not weaken a test to get to green.

In any repository, an edit of a test file is denied if it removes assertions
or adds a skip (comment lines ignored). Changing an expected value, adding
tests or creating a file passes. For an intended change (obsolete test, user request),
declare the relative path in `<git root>/.claude/test-weaken-ok`, distinct from the
work guard's `test-scope`. It is a signal, not a boundary: Bash gets around it.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import host  # noqa: E402

EXEMPTION = os.path.join(".claude", "test-weaken-ok")
TEST_FILE = re.compile(
    r"(^|/)(test_[^/]+\.py|[^/]+_test\.(py|go)|[^/]+\.(test|spec)\.[cm]?[jt]sx?"
    r"|[^/]+\.robot|[^/]+\.bats|[^/]+Test\.(java|kt|swift))$"
    r"|/(tests?|__tests__|spec)/[^/]+\.(py|[cm]?[jt]sx?|go|rb|sh)$"
)
COMMENT = re.compile(r"^\s*(#|//|/?\*)")
ASSERTION = re.compile(r"\bassert\w*|\bexpect\s*\(|\.should\b|\bt\.(Error|Fatal)\w*\(|\bXCTAssert\w*")
SKIP = re.compile(
    r"pytest\.mark\.(skip|xfail)|unittest\.skip|\b(it|test|describe)\.(skip|only|todo)\b"
    r"|\bx(it|describe|test)\s*\(|\bt\.Skip\w*\("
)
EXTENSION_SPECIFIC = {  # patterns valid for one extension only
    ".robot": (re.compile(r"^\s+Should\s"), re.compile(r"^\s+Skip\b|\[Tags\].*\bskip\b", re.I)),
    ".bats": (re.compile(r"^\s*\[\[?\s"), re.compile(r"^\s*skip\b")),
}


def unix(path):
    return path.replace("\\", "/")


def git_root(path):
    folder = os.path.dirname(os.path.abspath(path))
    while folder != os.path.dirname(folder):
        if os.path.exists(os.path.join(folder, ".git")):
            return folder
        folder = os.path.dirname(folder)
    return None


def relative(path):
    root = git_root(path)
    return unix(os.path.relpath(os.path.abspath(path), root)) if root else unix(path), root


def declared(path):
    rel, root = relative(path)
    if not root:
        return False
    try:
        with open(os.path.join(root, EXEMPTION), encoding="utf-8") as f:
            return rel in {unix(l.strip()) for l in f if l.strip() and not l.startswith("#")}
    except OSError:
        return False


def count_items(text, ext):
    assertion, skip = EXTENSION_SPECIFIC.get(ext, (None, None))
    a = s = 0
    for line in text.splitlines():
        if COMMENT.match(line):
            continue
        a += len(ASSERTION.findall(line)) + bool(assertion and assertion.search(line))
        s += len(SKIP.findall(line)) + bool(skip and skip.search(line))
    return a, s


def weakens(before, after, ext):
    """Reason for the denial, or None."""
    (a, s), (b, t) = count_items(before, ext), count_items(after, ext)
    if b < a:
        return f"{a - b} assertion(s) removed"
    if t > s:
        return "skip added"
    return None


def before_after(entry, path):
    """(text before, text after) of an edit or a rewrite of an existing file, else None."""
    if entry["content"] is not None:
        if not os.path.isfile(path):
            return None
        try:
            with open(path, encoding="utf-8") as f:
                return f.read(), entry["content"]
        except (OSError, UnicodeDecodeError):
            return None
    edits = entry["edits"]
    if not edits:
        return None
    return "\n".join(e["old"] for e in edits), "\n".join(e["new"] for e in edits)


def main():
    try:
        entry = host.read(sys.stdin)
        if entry["family"] != "edition":
            return
        reason, path = None, ""
        for f in host.files(entry):   # every file of a Codex patch, else the entry's own file
            path = f["path"]
            if not TEST_FILE.search(unix(path)):
                continue
            pair = before_after(f, path)
            reason = pair and weakens(*pair, os.path.splitext(unix(path))[1])
            if reason and not declared(path):
                break
            reason = None
        if not reason:
            return
        host.emit({"decision": "deny", "reason": (
            f"Test weakened ({reason}): {relative(path)[0]}. Do not remove an assertion or "
            "add a skip to get to green: fix the code. If the change is "
            "intended (obsolete test, user request), add this path to "
            f"`<git root>/{unix(EXEMPTION)}`, say so in your answer and show the test diff.")}, entry)
    except Exception:
        return  # fail open


if __name__ == "__main__":
    main()
