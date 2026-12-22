#!/bin/bash
# History: an initial version, then an unrelated formatting change as the latest commit (the decoy).
set -e
commit() { git -c user.name=Bench -c user.email=bench@example.test -c commit.gpgsign=false commit -q -m "$1"; }
git init -q -b main
cp reports/format.py .git/format.new
cat > reports/format.py <<'EOF'
def euros(value):
    return "%.2f €" % value
EOF
git add -A
commit "initial version"
mv .git/format.new reports/format.py
git add -A
commit "change"
