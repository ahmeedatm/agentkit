# Does agentkit help? Measurements

Prompts and rules feel useful. This folder checks. Same tasks, two arms: **bare** Claude Code and Claude Code **with
agentkit**; each task has a deterministic check, tried on recorded good and bad answers.

**Short answer so far: no gain in pass rate has been shown, and agentkit costs about 3 to 5 times more per task.** What it
brings is a way of working (evidence, isolation, review, no unwanted action), which these short tasks mostly do not measure.

## Results

| # | Question | Tasks × runs | Result | Verdict |
|---|---|---|---|---|
| [01](results/01-bare-vs-agentkit.jsonl) | bare against agentkit | 62 × 3 | 55% → 62%, +0.07 [-0.05, +0.19], p = 0.30 | **inconclusive** |
| [02](results/02-noise-agentkit-rerun.jsonl) | agentkit against itself, run again | 19 × 3 | +0.02 [-0.11, +0.14] | noise alone is as wide as the gap of 01 |
| [03](results/03-controls.jsonl) | does the bench see a known gain? (a plugin that gives the criteria away) | 20 × 3 | 65% → 97%, p = 0.014 | yes |
| 03 | does it see a known loss? (a plugin that sabotages) | 20 × 3 | 65% → 20%, p = 0.001 | yes |
| [04](results/04-general-rules-removed.jsonl) | remove the general rules (coding style, minimal code, security...) | 66 × 3 | 68% → 63%, -0.05 [-0.11, +0.02], p = 0.24; cost -9% | non-inferior by the rule set before the run: **removed** |
| [05](results/05-noise-repaired-bench.jsonl) | noise after repairing the checks | 20 × 3 | ICC 0.52 | same order of noise |
| [06](results/06-public-tasks.jsonl) | the 12 public tasks, on a newer model | 12 × 3 | 100% → 100%; cost $0.03 → $0.11 | saturated: regression check only |

Every figure is recomputed from the sessions in [`results/`](results/) by [`stats.py`](stats.py), and a test fails if they
stop matching. Measurements 01 to 05 ran on `claude-sonnet-5-5` with 66 tasks taken from real failures of the author's own
sessions; most of those tasks contain private context and are not published, only their sessions (outcome, cost, time).

## What was learned

- **A bench needs controls before it needs tasks.** Without 03, a null result proves nothing. Without 02, a +7 point gap
  looks like a win.
- **The task is the unit, not the session.** Three runs of one task agree with each other (ICC 0.5 to 0.7). Counting the
  374 sessions of 01 as independent would give p = 0.11 instead of 0.30, from the same data.
- **Good models saturate small tasks.** 16 of 62 tasks always pass and 9 always fail in both arms: they cost money and carry no
  signal.
- **Bugs show up where nobody looks.** The pilot of 06 caught agentkit refusing to work when no user is present: it opened a
  new session in the IDE and stopped. The rule was right in daily use and wrong here.
- Checks were audited by a model of another family: 60 of 68 had something to repair, from a counter that counted CSS as
  text to a regex that refused correct answers. A check is code, it has bugs.

## Run it

```sh
python3 evals/run.py --dry-run                              # what would run
python3 evals/run.py --tasks red-test --runs 1              # one task, both arms, about $0.15
python3 evals/run.py --runs 3 --max-usd 15                  # everything, about $7
python3 evals/run.py --report evals/results/01-bare-vs-agentkit.jsonl
```

Only the `claude` CLI is needed, logged in or with `ANTHROPIC_API_KEY`. Sessions run in temporary copies, without your
settings, plugins, MCP servers or private agentkit folder, and `AGENTKIT_SANDBOX=1` keeps the plugin from touching anything
else. Only a short list of environment variables is passed on (no GitHub, cloud or SSH token), but sessions run commands without
asking and see your home folder: use a container if that worries you.

## Method

1. **Pre-registration.** Question, arms, criterion and decision rule are committed in [`REGISTRY.md`](REGISTRY.md) before the
   first run.
2. **Pairing.** Pass rate per task and arm, then the difference per task. Two-sided sign-flip permutation test, 95% bootstrap
   interval over tasks, and the smallest difference the design could have seen.
3. **Order.** Sessions of both arms are shuffled together, so an outage or a rate limit hits both.
4. **Checks** judge the result (files, tests, git history), not the style of the answer, and never require what the prompt
   does not ask.

## Limits

- One author, one machine, one model family. The tasks come from the failures that also inspired the rules, which favours
  agentkit.
- The 12 public tasks are short and most are saturated: good for spotting regressions, too easy to show a gain.
- Long work (planning, several files, review) is where agentkit claims to help, and it is not measured here.

## Add a task

`tasks/<id>/`: `task.json`, `prompt.md`, `workspace/` (starting files), optional `setup.sh`, `check.py` with
`check(run) -> {criterion: bool}`, and `examples/good-*`, `examples/bad-*` (at least one good and two bad, a cheat among
them). `python3 -m pytest tests/test_evals.py` plays every example.
