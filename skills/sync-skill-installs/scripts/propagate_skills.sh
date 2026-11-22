#!/bin/sh
# ~/.agents/skills -> Antigravity/Gemini CLI (~/.gemini/config/skills symlinks) and every
# T3 Code Antigravity provider home (copies). No repo needed.
[ -d "$HOME/.agents/skills" ] || { echo "SKIP: no ~/.agents/skills"; exit 0; }
mkdir -p "$HOME/.gemini/config/skills"
for d in "$HOME"/.agents/skills/*/; do n=$(basename "$d"); ln -sfn "../../../.agents/skills/$n" "$HOME/.gemini/config/skills/$n"; done
for p in "$HOME"/.t3/userdata/providers/antigravity/*/; do
  [ -d "$p" ] || continue
  mkdir -p "$p/config/skills"
  rsync -aL --delete --exclude='__pycache__' "$HOME/.agents/skills/" "$p/config/skills/"
done
echo "propagated to ~/.gemini/config/skills and T3 Antigravity providers"
