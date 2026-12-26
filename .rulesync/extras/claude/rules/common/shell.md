---
on-demand: Before a zsh command with a loop, a variable or quotes, or a remote script over ssh
---
# Shell: pitfalls already hit

- zsh: an unquoted variable is not split (`files="a b"; for f in $files` does a single pass): use an array `files=(a b)` or a function `on_device(){ adb -s x "$@"; }`. Write `"${c}:refs/heads/x"` (`"$c:refs"` is read as the `:r` modifier).
- zsh: a wildcard that matches no file stops the command, often the rest of the line too: quote it when it is meant for the command (`--include='*.md'`), and list files that may not exist with `find dir -name '*.log'`.
- zsh: a function named like one of the user's aliases (`g`, `rd`) is a parse error: give it a longer name.
- Remote script: write it locally, `scp`, then `ssh host python3 f.py`; never a heredoc nested in `ssh '…'`. Read the real key names of a `.env` before using them.
