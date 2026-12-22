#!/usr/bin/env python3
"""Runs the bench: the same tasks with bare Claude Code and with agentkit, then compares.

  python3 evals/run.py --dry-run                      what would run, nothing is launched
  python3 evals/run.py --runs 3 --max-usd 15          2 arms x every task x 3 runs
  python3 evals/run.py --tasks red-test --runs 1      one task
  python3 evals/run.py --report evals/results/x.jsonl compare two arms of an existing file

Needs only the `claude` CLI, logged in or with ANTHROPIC_API_KEY. Each session starts in a fresh copy of the task's files,
without your own settings, plugins, MCP servers or private agentkit folder; the agentkit arm only adds this repository's
plugin. Sessions run commands without asking: tasks are harmless, but use a container if you do not trust them."""
import argparse
import datetime
import json
import os
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness  # noqa: E402
import stats  # noqa: E402

PLUGIN = Path(__file__).resolve().parent.parent / "claude"
ARMS = ("bare", "agentkit")
# Only what a session needs: neither the caller's own session, nor its tokens (GitHub, cloud, SSH agent).
KEPT = ("PATH", "HOME", "USER", "LOGNAME", "SHELL", "TMPDIR", "TERM", "LANG", "LC_", "ANTHROPIC_", "CLAUDE_CODE_OAUTH_TOKEN",
        "CLAUDE_CONFIG_DIR", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "SSL_CERT_", "NODE_EXTRA_CA_CERTS")


def command(task, arm, model):
    cmd = ["claude", "-p", "--output-format", "stream-json", "--verbose", "--model", model,
           "--setting-sources", "project", "--strict-mcp-config", "--no-session-persistence",
           "--max-turns", str(task["max_turns"]), "--permission-mode", "bypassPermissions",
           "--tools", ",".join(task["tools"] + (["Skill", "Agent", "TaskCreate", "TaskUpdate"] if arm == "agentkit" else []))]
    return cmd + (["--plugin-dir", str(PLUGIN)] if arm == "agentkit" else [])


def environment(home):
    keep = {k: v for k, v in os.environ.items() if k in KEPT or k.startswith(tuple(p for p in KEPT if p.endswith("_")))}
    return dict(keep, AGENTKIT_CONFIG=str(home / "no-private-folder"), XDG_STATE_HOME=str(home / "state"),
                AGENTKIT_SANDBOX="1")   # a measurement never touches the machine: no installer, no session in the IDE


def play(name, arm, run, model):
    task = harness.load(name)
    with tempfile.TemporaryDirectory(prefix="agentkit-eval-") as d:
        d = Path(d)
        original, workspace = harness.prepare(name, d / "original"), harness.prepare(name, d / "workspace")
        try:
            r = subprocess.run(command(task, arm, model), input=harness.prompt(name), cwd=workspace, env=environment(d),
                               capture_output=True, text=True, timeout=task["timeout_s"])
            stream, error = r.stdout, r.stderr.strip()[-300:]
        except subprocess.TimeoutExpired as e:
            stream = e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else e.stdout or ""
            error = "timeout"
        final, texts, calls, summary = harness.read_session(stream)
        row = {"task": name, "kind": task["kind"], "arm": arm, "run": run, "passed": False, "criteria": {}, **summary,
               "date": datetime.date.today().isoformat()}
        if summary["partial"]:
            return dict(row, error=error or "no result")
        if ("agentkit" in summary["plugins"]) != (arm == "agentkit"):
            return dict(row, partial=True, error="wrong arm: plugins %s" % summary["plugins"])
        row["criteria"] = harness.check(name, harness.Run(workspace, original, final, texts, calls))
        row["passed"] = all(row["criteria"].values())
        return row


def report(rows, base="bare", other="agentkit"):
    c = stats.compare(rows, base, other)
    pct = lambda x: "%.0f%%" % (100 * x)
    lines = [
        "%s %s, %s %s over %d tasks" % (base, pct(c["base_rate"]), other, pct(c["other_rate"]), c["tasks"]),
        "difference %+.2f, 95%% interval [%+.2f, %+.2f], paired permutation p = %.2f" % (c["difference"], *c["ci95"], c["p"]),
        "better on %d tasks, worse on %d; both always pass %d, both always fail %d"
        % (c["better"], c["worse"], len(c["always_passed"]), len(c["always_failed"])),
    ]
    if c["better"] + c["worse"]:
        lines.append("a true difference under about %.2f would not be visible with these tasks" % c["smallest_visible"])
    for label, key, fmt in (("cost", "median_cost", "$%.2f"), ("turns", "median_turns", "%.0f"), ("time", "median_seconds", "%.0f s")):
        if None not in c[key]:
            lines.append("median %s per run: %s against %s" % (label, fmt % c[key][0], fmt % c[key][1]))
    partial = sum(bool(r.get("partial")) for r in rows)
    return "\n".join(lines + (["%d partial run(s) left out" % partial] if partial else []))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--tasks", nargs="*", default=None, choices=harness.names(), metavar="TASK")
    p.add_argument("--runs", type=int, default=1)
    p.add_argument("--model", default="sonnet")
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--max-usd", type=float, default=5.0, help="stop launching once this cost is reached (default 5)")
    p.add_argument("--output", type=Path, default=None)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--report", type=Path, default=None, help="only compare the arms of this file")
    p.add_argument("--arms", nargs=2, default=ARMS, metavar=("BASE", "OTHER"), help="arms compared by --report")
    a = p.parse_args(argv)
    if a.report:
        print(report([json.loads(l) for l in a.report.read_text(encoding="utf-8").splitlines() if l], *a.arms))
        return 0
    plan = [(t, arm, n) for n in range(1, a.runs + 1) for t in (a.tasks or harness.names()) for arm in ARMS]
    random.Random(0).shuffle(plan)   # an outage or a rate limit hits both arms alike
    print("%d sessions, model %s, stop at $%.2f" % (len(plan), a.model, a.max_usd))
    if a.dry_run:
        for t, arm, n in sorted(plan):
            print("  %-24s %-9s run %d" % (t, arm, n))
        return 0
    output = a.output or Path("evals-%s.jsonl" % datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    rows, spent = [], 0.0

    def one(item):
        return play(*item, a.model) if spent < a.max_usd else None
    with ThreadPoolExecutor(a.jobs) as pool, output.open("a", encoding="utf-8") as f:
        for item, row in zip(plan, pool.map(one, plan)):
            if row is None:
                continue
            spent += row.get("cost_usd") or 0
            rows.append(row)
            f.write(json.dumps(row) + "\n")
            f.flush()
            failed = [k for k, v in row["criteria"].items() if not v]
            print("%-24s %-9s run %d  %s  $%.2f %s" % (*item, "partial" if row["partial"] else "pass" if row["passed"] else "FAIL",
                                                      row.get("cost_usd") or 0, row.get("error") or ", ".join(failed)), flush=True)
    if len(rows) < len(plan):
        print("stopped at $%.2f: %d of %d sessions run" % (spent, len(rows), len(plan)))
    print("\n%s\n\nrows: %s" % (report(rows), output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
