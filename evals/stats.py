"""Statistics of the bench. Standard library only; every random function takes its seed.

The unit is the task, not the session: runs of one task are correlated (ICC 0.5 to 0.7 here), so sessions are first
averaged per task and arm, then compared pairwise."""
import itertools
import math
import random
import statistics


def pass_rates(rows, arm):
    """{task: share of passed runs} for one arm, partial runs left out."""
    by_task = {}
    for r in rows:
        if r["arm"] == arm and not r.get("partial"):
            by_task.setdefault(r["task"], []).append(bool(r["passed"]))
    return {t: statistics.fmean(v) for t, v in by_task.items()}


def permutation(diffs, seed=0, exact_max=20, draws=100_000):
    """Two-sided paired sign-flip test on the non-zero differences; exact up to `exact_max` of them."""
    d = [x for x in diffs if x]
    if not d:
        return 1.0
    observed = abs(sum(d)) - 1e-9
    if len(d) <= exact_max:
        return sum(abs(sum(s * x for s, x in zip(signs, d))) >= observed
                   for signs in itertools.product((1, -1), repeat=len(d))) / 2 ** len(d)
    rng = random.Random(seed)
    hits = sum(abs(sum(x if rng.getrandbits(1) else -x for x in d)) >= observed for _ in range(draws))
    return (hits + 1) / (draws + 1)


def bootstrap(diffs, seed=0, draws=10_000):
    """95% interval of the mean difference, tasks resampled."""
    rng = random.Random(seed)
    n = len(diffs)
    means = sorted(statistics.fmean(rng.choices(diffs, k=n)) for _ in range(draws))
    return means[int(0.025 * (draws - 1))], means[math.ceil(0.975 * (draws - 1))]


def smallest_visible(diffs):
    """Approximate smallest true difference this many tasks can detect (80% power, two-sided 5%)."""
    if len(diffs) < 2:
        return float("nan")
    return 2.8 * statistics.stdev(diffs) / math.sqrt(len(diffs))


def compare(rows, base, other, seed=0):
    """Paired comparison of two arms, over the tasks both completed."""
    a, b = pass_rates(rows, base), pass_rates(rows, other)
    tasks = sorted(set(a) & set(b))
    if not tasks:
        raise ValueError("no task completed by both arms")
    diffs = [b[t] - a[t] for t in tasks]
    low, high = bootstrap(diffs, seed)

    def median(arm, field):
        values = [r[field] for r in rows if r["arm"] == arm and not r.get("partial") and r.get(field) is not None]
        return statistics.median(values) if values else None
    return {
        "tasks": len(tasks), "base": base, "other": other,
        "base_rate": statistics.fmean(a[t] for t in tasks), "other_rate": statistics.fmean(b[t] for t in tasks),
        "difference": statistics.fmean(diffs), "ci95": (low, high), "p": permutation(diffs, seed),
        "smallest_visible": smallest_visible(diffs),
        "better": sum(d > 0 for d in diffs), "worse": sum(d < 0 for d in diffs),
        "always_failed": [t for t in tasks if a[t] == b[t] == 0],
        "always_passed": [t for t in tasks if a[t] == b[t] == 1],
        "median_cost": (median(base, "cost_usd"), median(other, "cost_usd")),
        "median_turns": (median(base, "turns"), median(other, "turns")),
        "median_seconds": (median(base, "seconds"), median(other, "seconds")),
    }
