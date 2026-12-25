---
name: go
description: 'Starts a task in a new worktree + session: an agent session receives the request and carries it to a testable result, visible in the IDE (T3 Code, Orca or terminal). Branch set to the repo''s convention. Invoke with /agentkit:go followed by the request, or when the user says "start this in a worktree", "start a session on…", "open a worktree for…", "do this in a separate session", "give this to another agent" (French: « lance ça dans un worktree », « démarre une session sur… », « ouvre un worktree pour… », « fais ça dans une session à part », « donne ça à un autre agent »). Does not follow the launched session: control returns at once. Already in a fresh worktree → no new session, the task is done in place.'
argument-hint: "<request> (ticket reference, repo name: optional in the text)"
allowed-tools: Bash
---

# /agentkit:go: one worktree + one agent session per request

The request is `$ARGUMENTS`. Empty → ask for the request and stop.

Answer in the user's language.

This is a **handoff**: the new session owns the task. Do not implement it here,
do not wait for it to finish. Only exception: the session is already running in a fresh
worktree (step 0).

Under T3 (`ide channel` prints `t3`): a handoff only when the user asks for a separate session; otherwise do the task in this thread (rule `channel/t3.md`).

Headless session (the context line ends with `headless`): no new session, nobody would follow it. Do the task here.

## 0. Where am I?

```bash
git rev-parse --path-format=absolute --git-dir --git-common-dir  # two different paths = linked worktree
git branch --show-current
base=$(git symbolic-ref -q --short refs/remotes/origin/HEAD || echo origin/master)
git rev-list --count "$base"..HEAD          # commits specific to the branch
git status --porcelain --untracked-files=no # changes in progress
```

- `--git-dir` = `--git-common-dir` (main repo), or command failing → steps 1 to 5, as usual.
- linked worktree **and** fresh (0 own commit, no change) → **no
  new worktree and no new session**. The task is done here:
  1. prepare the parameters of step 2 (ticket, branch);
  2. dev with a convention branch → `git branch -m <branch>`;
  3. `${CLAUDE_PLUGIN_ROOT}/bin/ide state "starting: [<key> ]<5-word summary>" --status in-progress`
     (the key goes in the text; with no card under this channel, the command says so and returns 0);
  4. apply the frame of step 3 to yourself and carry out the task in
     this session, without handing back.

  Several tasks (step 1): the first is done here, the others are handed off.
- linked worktree with commits or changes → this worktree carries another task.
  Steps 1 to 5, as usual.

## 1. Split

One handoff per independent task. The request clearly lists several unrelated tasks
(list, "and also…") → one handoff per task, each with its piece of the request word for
word. In doubt → a single one.

## 2. Prepare the parameters

- **Repo**: the current repo by default (the cwd's repository). A request that clearly
  targets another repo (link, name mentioned) → its local path, passed with `--repo <path>`
  (under Orca, `orca repo list --json` gives the known repositories). Doubt between two repos → ask.
- **Ticket**: ticket reference in the request → in the name and the brief.
  No key → nothing. Never create a ticket here.
- **Worktree name**: kebab-case, 40 characters max, no accents.
  `<lowercase-key>-<3-4-words>` with a ticket, otherwise `<3-4-words>`.
- **Branch**: set right away to the repo's convention, with `--branch`.

  | Repo | Branch |
  |---|---|
  | other | no `--branch` (the branch takes the worktree's name); the session renames it per the repo's convention |

- **Model / effort**: only if the user names one → `--model` / `--effort` (under Orca).

## 3. The brief sent to the session

The request copied **word for word**, then the frame. Do not rewrite the request.
Remove the bracketed lines that do not apply.

```text
<request as is>

Frame:
- You are in a dedicated worktree. Do not create another one.
- [Branch `<branch>` already follows the repo's convention.] [Temporary branch: rename it per the repo's convention before the first commit. Without a ticket key, ask me for it.]
- Follow the repo's instructions and rules.
- Non-trivial task: short plan, then wait for my go. Then carry on to the verified result without stopping between steps. Stop only for a decision that is mine or an action that needs my agreement.
- Update the card at every step: `${CLAUDE_PLUGIN_ROOT}/bin/ide state "<state in one line>"`. That is where I look to see where you are (under a channel with no card, the command says so: report progress in your messages).
- Final message: what works with the proof, how I test it myself (concrete steps, or a trial ready with the repo's skill), what remains.
- Delivery: follow the repo's flow (repo rules). Once the local result is ready, deliver on your own: commit, push, PR, pipeline watched until green (autonomy.md). Merge only on my go, then `ide state "<state>" --status completed` on the card. Do not delete your own worktree: it stays for what follows, it is tidied later.
- Answer in the language of the request above.
```

## 4. Create the worktree and launch the agent (AI relay)

`ide session` creates the worktree with git (`~/orca/workspaces/<repo>/<name>`, a neutral location: Orca or
a terminal can pick up the session), then launches the agent in it according to the channel (Orca: `orca agent launch`;
T3: no git worktree here, `t3 thread start --worktree` creates it and starts the thread, the JSON line adds `thread` and `link`;
terminal: path printed, code 3 = open a session in it).
The brief goes through a quoted heredoc: quotes and `$` in the request stay intact.
Under Orca only, if `~/.orca/equipe/bin/agent-actif.sh` exists, use it to choose `--agent` and `--model`
according to the current quota (Claude → Antigravity → free OpenCode, excluding the employer's sensitive data). Pass `--public`
only if the task and the repo touch no employer data (otherwise omit it: sensitive
by default). If the script exits with code 3 (Claude + Antigravity exhausted on a sensitive task),
stop and display its message without switching to free OpenCode.

```bash
PUBLIC=""   # PUBLIC=1 only if neither the task nor the repo touches employer data
IDE="${CLAUDE_PLUGIN_ROOT}/bin/ide"
BRIEF=$(cat <<'KICKOFF_EOF'
<brief of step 3>
KICKOFF_EOF
)
extra=()
AGENT_ID=claude
if [[ "$("$IDE" channel)" == orca && -x "$HOME/.orca/equipe/bin/agent-actif.sh" ]]; then
  pair=$("$HOME/.orca/equipe/bin/agent-actif.sh" --pair ${PUBLIC:+--public} --texte "$BRIEF") || exit $?
  read -r AGENT_ID AGENT_MODEL <<< "$pair"
  if [[ -n "$AGENT_MODEL" ]]; then extra=(--model "$AGENT_MODEL"); fi
fi
"$IDE" session --name <name> \
  [--repo <path>] [--branch <branch>] \
  --agent "$AGENT_ID" "${extra[@]}" [--effort <level>] \
  --comment "starting: <5-word summary>" \
  "$BRIEF"
```

- No `--base`: the repo's base (`origin/HEAD`, fallback `origin/main`, `origin/master`) applies.
- The user's view does not change: the worktree appears in the sidebar (Orca).
- Code 3 under `terminal`: the worktree exists, the agent is not launched. Give the path to the user.
- Folder already existing → another name, never overwrite. Any other error → display it as is and stop.

## 5. Check and hand back

The first output line of `ide session` is JSON: `{"channel","path","branch"}`, followed by the output
of the IDE's CLI. Check:

- the path exists and the branch is the right one (`git -C <path> branch --show-current`);
- under Orca, the JSON response of `orca agent launch`: `result.launch.prompt.outcome` at `journaled` or
  `handed-to-terminal` = brief delivered. Not delivered → send it once:
  `orca terminal send --terminal <handle> --text "$BRIEF" --enter --wait-submit 15 --json`;

- card visible: `ide session` makes the repo visible in Orca (`repo set ... show`) then checks that the worktree
  is listed. Code 4 = session launched but card invisible: run `orca repo set --repo path:<repo>
  --external-worktree-visibility show --json`, recheck `orca worktree list --repo path:<repo> --json`, and say so.
  Never work around it by creating the worktree by hand;

`--comment` in step 4 already sets the new session's card (Orca). `ide state` only targets the current
worktree: do not call it here for the launched session.

Final answer, one line per handoff, nothing else:

```
**<N> session(s) launched.**

- `<name>` : repo `<repo>` (`<worktree path>`), branch `<branch>`, brief <delivered|not delivered>
```

Always name the repo.
