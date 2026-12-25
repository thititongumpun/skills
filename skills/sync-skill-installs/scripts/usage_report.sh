#!/bin/sh
# For each Claude Code profile on this machine, write a report of plugins, skills and MCP
# servers with how often they were called. Changes nothing.
here=$(cd "$(dirname "$0")" && pwd)
for scan in "$here/../../trim-unused-agent-tools/scripts/scan.py" \
            "$HOME/.agents/skills/trim-unused-agent-tools/scripts/scan.py"; do
  [ -f "$scan" ] && break
done
[ -f "$scan" ] || { echo "SKIP usage report: trim-unused-agent-tools is not installed"; exit 0; }
out="$HOME/.cache/skill-usage"
mkdir -p "$out" && chmod 700 "$out"
seen=:
report() {  # $1 = profile folder; the default profile keeps its state file outside the folder
  [ -d "$1" ] || return 0
  real=$(cd "$1" && pwd -P)
  case "$seen" in *":$real:"*) return 0 ;; esac
  seen="$seen$real:"
  name=$(basename "$real" | sed 's/^\.//')
  if [ "$real" = "$(cd "$HOME/.claude" 2>/dev/null && pwd -P)" ]; then
    env -u CLAUDE_CONFIG_DIR python3 "$scan" --days 90 --json --report "$out/$name.md" >"$out/$name.json"
  else
    CLAUDE_CONFIG_DIR="$real" python3 "$scan" --days 90 --json --report "$out/$name.md" >"$out/$name.json"
  fi && echo "usage report for $1 on $(hostname): $out/$name.md" || echo "PROBLEM: usage scan failed for $1"
}
report "$HOME/.claude"
report "$HOME/.claude-api"
[ -z "${CLAUDE_CONFIG_DIR:-}" ] || report "$CLAUDE_CONFIG_DIR"
