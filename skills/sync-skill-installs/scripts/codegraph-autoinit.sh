#!/bin/sh
# SessionStart hook (Claude Code, Codex): index the current git repo with CodeGraph once if it is large, in the background.
cat >/dev/null 2>&1   # drain the hook's JSON stdin
command -v codegraph >/dev/null 2>&1 || exit 0
root=$(git -C "${CLAUDE_PROJECT_DIR:-$PWD}" rev-parse --show-toplevel 2>/dev/null) || exit 0
case "$root" in "$HOME"|/|/mnt/*) exit 0 ;; esac   # never home/root; /mnt/* is too slow on WSL
[ -d "$root/.codegraph" ] && exit 0
files=$(git -C "$root" ls-files | wc -l)   # in a small repo plain search costs less than the index
[ "$files" -ge "${CODEGRAPH_MIN_FILES:-500}" ] || exit 0
log="$HOME/.cache/codegraph-autoinit/$(basename "$root").log"
mkdir -p "${log%/*}"
nohup codegraph init "$root" >"$log" 2>&1 </dev/null &
echo "CodeGraph: first-time indexing $root in the background (log: $log). codegraph_* tools load next session."
