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

**Result.** 72 complete sessions, none partial, $5.14, `claude-sonnet-5-6`, Claude Code 2.1.354. Both arms pass 12 tasks of 12,
3 runs of 3: no difference, as expected, and nothing can be concluded about a gain (every task is saturated).
`cache-bug` and `two-commits`, failed by agentkit in the pilot, now pass 3 times out of 3: the headless fix holds.
Median per run, bare against agentkit: $0.03 against $0.11, 4 turns against 11, 10 s against 18 s.

These tasks stay as a regression check. Showing a gain needs harder and longer tasks.
