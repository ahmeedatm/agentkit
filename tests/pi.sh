#!/usr/bin/env bash
# Tests of the pi package (node --test) with the packages shipped by pi. pi absent: skipped, and says so.
set -eu
cd "$(dirname "$0")/.."
agent="$HOME/.pi/agent"
version=$(cat "$agent/install/current-version" 2>/dev/null || true)
modules="$agent/install/releases/$version/node_modules"
if [ -z "$version" ] || [ ! -d "$modules" ]; then echo "pi tests: skipped (pi absent)"; exit 0; fi
tmp=$(mktemp -d)
trap 'rm -r "$tmp"' EXIT
cp -R claude/pi "$tmp/pi"
cp claude/models.json "$tmp/"
ln -s "$modules" "$tmp/node_modules"
cd "$tmp" && node --test pi/tests/*.test.mjs
