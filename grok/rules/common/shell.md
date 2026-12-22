---
on-demand: Before a zsh command with a loop, a variable or quotes, or a remote script over ssh
---
# Shell: pitfalls already hit

- zsh: an unquoted variable is not split (`files="a b"; for f in $files` does a single pass): use an array `files=(a b)` or a function `ad(){ adb -s x "$@"; }`. Write `"${c}:refs/heads/x"` (`"$c:refs"` is read as the `:r` modifier).
- zsh: unquoted `echo ===` and `--include=*.md` make the whole line fail. Write `echo '-----'`, `--include='*.md'`.
- Remote script: write it locally, `scp`, then `ssh host python3 f.py`; never a heredoc nested in `ssh '…'`. Read the real key names of a `.env` before using them.
