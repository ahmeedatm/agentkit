#!/bin/sh
# Fast guard for courier.py: outside Grok (GROK_HOOK_EVENT unset), no Python is started on each tool call.
[ -n "${GROK_HOOK_EVENT:-}" ] || exit 0
exec python3 "$(dirname "$0")/courier.py"
