#!/bin/sh
# Every pack to latest: all enabled Claude Code plugins, then the npx skill packs in ~/.agents/skills.
# No repo needed. Missing CLI = that part is skipped, not an error.
if command -v claude >/dev/null 2>&1; then
  claude plugin marketplace update
  claude plugin list --json | python3 -c 'import json,sys; [print(p["id"]) for p in json.load(sys.stdin) if p.get("enabled")]' |
    while read -r p; do printf '%s: ' "$p"; claude plugin update "$p" </dev/null 2>&1 | tail -1; done
else echo "SKIP plugins: claude not on PATH"; fi
if ! command -v npx >/dev/null 2>&1; then
  echo "SKIP npx skills: npx not on PATH"
  exit 0
fi

# Seed the maintained packs when absent. Codex is the common discovery directory.
result=0
if [ -d "$HOME/.agents/skills" ]; then
  npx -y skills@latest update -g || result=1
fi
ensure_pack() {
  [ -f "$HOME/.agents/skills/$2/SKILL.md" ] && return 0
  npx -y skills@latest add "$1" -g -s '*' -a codex -y
}
ensure_pack thititongumpun/skills repo-heal || result=1
ensure_pack obra/superpowers using-superpowers || result=1
ensure_pack mattpocock/skills setup-matt-pocock-skills || result=1
exit "$result"
