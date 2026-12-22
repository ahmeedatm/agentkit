"""Cost of the Mac's Claude Code sessions, broken down by main session, agent and workflow role.

Reads ~/.claude/projects/**.jsonl and counts in dollars at API price: a common yardstick to
compare before and after a change, not what the subscription bills.
Usage: python3 agent_cost.py 2026-10-13 2026-10-17   (start included, end excluded)
"""
import collections
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path.home() / ".claude" / "projects"
LEDGER = Path.home() / ".claude" / "jev" / "decisions.jsonl"  # written by the Jev hooks (~/.local/share/agentkit/hooks/jev)
JEV_PRICE = 0.042  # $ per million tokens (TypeSafe System One)
# $ per million tokens: input, output, cache write, cache read (platform.claude.com/docs/en/about-claude/pricing, 2026-12-22).
PRICES = {
    "claude-fable-5-2": (8.0, 40.0, 10.0, 0.20),
    "claude-fable-5-1": (10.0, 50.0, 12.5, 0.25),
    "claude-opus-5-6": (4.0, 20.0, 5.0, 0.20),
    "claude-opus-5-5": (4.0, 20.0, 5.0, 0.20),
    "claude-sonnet-5-6": (2.0, 10.0, 2.5, 0.10),
    "claude-sonnet-5-5": (2.0, 10.0, 2.5, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.125, 0.01),
}
CACHE_FLOOR = 1_000_000  # below this, the rate of a line item says nothing
_SUFFIX = re.compile(r"(:[^:]*:\d+|:\d+)$")  # "verifier:correctness:0" → "verifier"


def cost(model: str, usage: dict) -> float:
    price = PRICES.get(model)
    if not price:
        return 0.0
    tokens = (usage.get("input_tokens", 0), usage.get("output_tokens", 0),
              usage.get("cache_creation_input_tokens", 0), usage.get("cache_read_input_tokens", 0))
    return sum(n * p for n, p in zip(tokens, price)) / 1e6


def _meta(file: Path) -> dict:
    try:
        return json.loads(file.with_name(file.stem + ".meta.json").read_text())
    except (OSError, ValueError):
        return {}


def role(file: Path, root: Path) -> str:
    parts = file.relative_to(root).parts
    if "subagents" not in parts:
        return "main session"
    meta = _meta(file)
    agent_kind = meta.get("agentType", "?")
    if "workflows" in parts:
        role = _SUFFIX.sub("", meta.get("description", "?"))[:40]
        return f"workflow:{role} / {agent_kind}"
    return f"agent:{agent_kind}"


def _responses(file: Path):
    try:
        lines = file.read_text(errors="ignore").splitlines()
    except OSError as err:
        print(f"unreadable, ignored: {file} ({err})", file=sys.stderr)
        return
    for text in lines:
        try:
            line = json.loads(text)
        except ValueError:
            continue
        message = line.get("message")
        if isinstance(message, dict) and message.get("usage"):
            yield line, message


def _period_responses(root: Path, since: str, until: str):
    """(line item, model, usage) of each response of the period, only once (resumed sessions = duplicates)."""
    seen = set()
    for file in sorted(root.rglob("*.jsonl")):
        post_key = role(file, root)
        for line, message in _responses(file):
            if not since <= line.get("timestamp", "")[:10] < until:
                continue
            key = (message.get("id"), line.get("requestId"))
            if key in seen:
                continue
            seen.add(key)
            yield post_key, message.get("model", ""), message["usage"]


def measure(root: Path, since: str, until: str) -> dict:
    cost_buckets = collections.defaultdict(float)
    for post_key, model, usage in _period_responses(root, since, until):
        cost_buckets[post_key] += cost(model, usage)
    return dict(cost_buckets)


def measure_cache(root: Path, since: str, until: str) -> dict:
    """Per line item: input, cache write and cache read tokens, total cost and write cost."""
    cost_buckets = collections.defaultdict(lambda: collections.Counter())
    for post_key, model, usage in _period_responses(root, since, until):
        writing = usage.get("cache_creation_input_tokens", 0)
        cost_buckets[post_key].update({
            "entry": usage.get("input_tokens", 0), "writing": writing,
            "reading": usage.get("cache_read_input_tokens", 0), "cost": cost(model, usage),
            "write_cost": cost(model, {"cache_creation_input_tokens": writing})})
    return {k: dict(v) for k, v in cost_buckets.items()}


def read_rate(c: dict) -> float:
    """Share of input tokens served by the cache: read / (input + write + read)."""
    total = c["entry"] + c["writing"] + c["reading"]
    return c["reading"] / total if total else 0.0


def show_cache(cache: dict) -> None:
    sums = {k: sum(c[k] for c in cache.values()) for k in ("entry", "writing", "reading", "cost", "write_cost")}
    print(f"Cache: read {100 * read_rate(sums):.0f}% of input tokens, "
          f"write {100 * sums['write_cost'] / (sums['cost'] or 1):.0f}% of cost")
    for name, c in sorted(cache.items(), key=lambda p: read_rate(p[1])):
        if c["entry"] + c["writing"] + c["reading"] >= CACHE_FLOOR:
            print(f"  read {100 * read_rate(c):3.0f}%, write {100 * c['write_cost'] / (c['cost'] or 1):.0f}% of cost "
                  f"(${c['cost']:.1f}, {(c['entry'] + c['writing'] + c['reading']) / 1e6:.1f} M tokens)  {name}")


def measure_jev(ledger: Path, since: str, until: str) -> dict:
    """Jev ledger decisions over the period: per hook and per choice, applied share, errors, cost."""
    hooks = collections.defaultdict(lambda: {"total": 0, "applied": 0, "choice": collections.Counter()})
    errors, tokens, latencies = 0, 0, []
    try:
        lines = ledger.read_text(errors="ignore").splitlines()
    except OSError:
        lines = []
    for text in lines:
        try:
            d = json.loads(text)
        except ValueError:
            continue
        if not isinstance(d, dict) or not since <= str(d.get("ts", ""))[:10] < until:
            continue
        tokens += d.get("tokens", 0)
        if d.get("choice") == "error":
            errors += 1
            continue
        c = hooks[d.get("crochet", "?")]
        c["total"] += 1
        c["applied"] += bool(d.get("applique"))
        c["choice"][d.get("choice", "?")] += 1
        latencies.append(d.get("ms", 0))  # without the errors: their latencies would skew the median
    return {"decisions": sum(c["total"] for c in hooks.values()) + errors, "errors": errors,
            "hooks": {k: {**v, "choice": dict(v["choice"])} for k, v in hooks.items()},
            "median_ms": int(statistics.median(latencies)) if latencies else 0, "tokens": tokens,
            "cost": tokens * JEV_PRICE / 1e6}


def print_jev(summary: dict) -> None:
    print(f"Jev: {summary['decisions']} decisions, {summary['errors']} errors, median {summary['median_ms']} ms, "
          f"${summary['cost']:.3f} ({summary['tokens']} tokens)")
    for name, c in sorted(summary["hooks"].items()):
        choice = ", ".join(f"{n} {k}" for k, n in sorted(c["choice"].items(), key=lambda x: -x[1]))
        print(f"  {name}: {c['total']} decisions, {c['applied']} applied "
              f"({100 * c['applied'] // c['total']}%): {choice}")


def main(argv: list) -> int:
    if len(argv) != 3 or not all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", a) for a in argv[1:]):
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    cost_buckets = measure(ROOT, argv[1], argv[2])
    total = sum(cost_buckets.values()) or 1.0
    print(f"Total {argv[1]} → {argv[2]}: ${sum(cost_buckets.values()):.0f}")
    for name, value in sorted(cost_buckets.items(), key=lambda p: -p[1]):
        if value >= 0.5:
            print(f"  ${value:7.1f}  {100 * value / total:4.1f}%  {name}")
    cache = measure_cache(ROOT, argv[1], argv[2])
    if cache:
        show_cache(cache)
    summary = measure_jev(LEDGER, argv[1], argv[2])
    if summary["decisions"]:
        print_jev(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
