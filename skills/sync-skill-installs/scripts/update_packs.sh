#!/bin/sh
# Every pack to latest: all enabled Claude Code plugins, then the npx skill packs in ~/.agents/skills.
# No repo needed. Missing CLI = that part is skipped, not an error.
result=0
# Private pack: needs GitHub access on this machine (gh auth login && gh auth setup-git).
MFEC=thititongumpun/mfec-skills
mfec_ok=0
GIT_TERMINAL_PROMPT=0 git ls-remote "https://github.com/$MFEC.git" HEAD >/dev/null 2>&1 && mfec_ok=1
[ "$mfec_ok" = 1 ] || echo "SKIP $MFEC: no GitHub access (run: gh auth login && gh auth setup-git)"

if command -v claude >/dev/null 2>&1; then
  if [ "$mfec_ok" = 1 ] && ! claude plugin list 2>/dev/null | grep -q 'mfec-skills@thititongumpun-mfec'; then
    { claude plugin marketplace add "$MFEC" && claude plugin install mfec-skills@thititongumpun-mfec; } || result=1
  fi
  claude plugin marketplace update
  claude plugin list --json | python3 -c 'import json,sys; [print(p["id"]) for p in json.load(sys.stdin) if p.get("enabled")]' |
    while read -r p; do printf '%s: ' "$p"; claude plugin update "$p" </dev/null 2>&1 | tail -1; done
else echo "SKIP plugins: claude not on PATH"; fi
if ! command -v npx >/dev/null 2>&1; then
  echo "SKIP npx skills: npx not on PATH"
  exit "$result"
fi

# Seed the maintained packs when absent. Codex is the common discovery directory.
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
if [ "$mfec_ok" = 1 ]; then
  # mfec-* copied here before the split are untracked by the lock and would block ensure_pack
  grep -q "\"source\": *\"$MFEC\"" "$HOME/.agents/.skill-lock.json" 2>/dev/null || rm -rf "$HOME"/.agents/skills/mfec-*
  ensure_pack "$MFEC" mfec-timesheet || result=1
fi
exit "$result"
