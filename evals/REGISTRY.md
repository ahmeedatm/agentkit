# Registry of measurements

One entry per measurement. The part above the line is written and committed **before** the first run; the result is added
below it, whatever it says. Sessions are never dropped by hand: a partial one (time-out, outage) is left out by rule and
counted.

## 06 | 2026-12-22 | public tasks: bare Claude Code against agentkit

- Question: does agentkit pass more of the 12 public tasks than bare Claude Code?
- Expectation: no visible difference. In the pilot (one run per arm) bare passed 12 of 12, so these tasks cannot show a gain;
  they can show a loss and a cost.
- What the pilot already showed: agentkit failed `cache-bug` and `two-commits`. With nobody to answer, it refused to write in
  the checkout and handed the work to a new session. The plugin now recognises a headless session and works in place; this
  measurement checks that fix.
- Arms: `bare`, `agentkit` (this commit). 12 tasks, 3 runs, `sonnet`, 2 sessions at a time, stop at $15.
- Single main criterion: pass rate per task, paired by task, two-sided sign-flip permutation, 5%.
- Decision rule: if agentkit is below bare on any task it fails 3 times out of 3, that is a bug of the plugin to fix, not
  noise to explain.
- Command: `python3 evals/run.py --runs 3 --max-usd 15 --output evals/results/06-public-tasks.jsonl`

--- nothing above this line changes after the first run ---
