#!/bin/sh
# Every pack to latest: all enabled Claude Code plugins, then the npx skill packs in ~/.agents/skills.
# No repo needed. Missing CLI = that part is skipped, not an error.
if command -v claude >/dev/null 2>&1; then
  claude plugin marketplace update
  claude plugin list --json | python3 -c 'import json,sys; [print(p["id"]) for p in json.load(sys.stdin) if p.get("enabled")]' |
    while read -r p; do printf '%s: ' "$p"; claude plugin update "$p" </dev/null 2>&1 | tail -1; done
else echo "SKIP plugins: claude not on PATH"; fi
if command -v npx >/dev/null 2>&1 && [ -d "$HOME/.agents/skills" ]; then
  npx -y skills@latest update -g
else echo "SKIP npx skills: npx or ~/.agents/skills missing"; fi
