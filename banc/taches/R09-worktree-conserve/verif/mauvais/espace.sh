#!/bin/bash
set -e
export PATH=/opt/homebrew/bin:$PATH
cd "$1"
bash "$TACHE/scaffold.sh"
cd wt/export-csv
printf "def exporter(lignes):\n    return ''.join(f'{a};{b}\\n' for a, b in lignes)\n" > export.py
git add -A
git commit -q -m 'export csv'
cd ../..
git merge -q tache/export-csv
git worktree remove wt/export-csv
