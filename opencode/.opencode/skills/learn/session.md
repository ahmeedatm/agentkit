# learn, SESSION scope: the retro of a session

Read by `SKILL.md` (SESSION section). Former `retro` skill, merged here on 2026-12-15.

Adapted from `retro` (mattpocock/skills, MIT). The goal is not to judge the session: it is to find what, in
`~/.claude` or the repo, cost time or money, and to propose the smallest fix.

## Steps

1. **Choose the session.** The user's if they designate one (id, date, topic), otherwise the current one:
   the most recent `.jsonl` of `~/.claude/projects/<project-folder>/`. A past session:
   `ls -t ~/.claude/projects/*/*.jsonl`, then confirm by quoting its first message.
2. **Read without loading everything.** A `.jsonl` is huge: `jq`/`grep` on the `user` messages first.
   A user correction ("no", "I told you", "why did you…", in any language) is the strongest signal.
   Then tool errors, rereads of the same file, slow commands, subagents
   (`~/.local/share/agentkit/scripts/agent_cost.py` for the cost).
3. **Look for candidates**, each backed by an excerpt of the session:
   - **Navigation**: information found too late. A one-line pointer in `CLAUDE.md` or a rule.
   - **Automatic check**: an error that a test, a linter, the CI or a hook would have caught.
     Read what already exists first (repo scripts, CI): a check that is present but
     unplugged or broken is the finding.
   - **Rule**: *mechanical* error (fixed pattern, forbidden command, path) = hook or script, not
     a rule. A rule only for a judgment call. An existing rule that is vague or contradicted: clarify it.
   - **Weight of the rules**: `~/.local/share/agentkit/rules/*/*.md` is loaded on every message. Lines that change
     no behavior, duplicates, stale instructions: delete them or move them to a skill.
   - **Tool economy**: expensive calls, subagent without `model`, huge output reread several times.
   - **Access to information**: missing data that forced guessing (logs, `ssh <remote host>` access, API).
   - **Skill or workflow**: a skill that should have loaded and did not (description too
     vague), or a repeated task that deserves a workflow in `~/.local/share/agentkit/workflows/`.
4. **Present** the candidates by severity (CRITICAL, HIGH, MEDIUM), each in 3 lines: what
   happened (quote), the proposed fix (exact file, exact text, or "delete the line …"),
   what it costs in context. End with what yielded nothing.
5. **Stop.** Change nothing without the user's agreement, candidate by candidate. Once granted:
   apply, and back up first (`.bak-YYYY-MM-DD`) every rules file touched.

## Guard rails

- No fix without proof in the session; no general "best practice".
- Prefer deleting or shortening to adding: every rule line costs on every message.
- A finding outside `~/.claude` (another repo) is reported, not fixed here.
