#!/usr/bin/env python3
"""Remove ~/.claude/skills and ./.claude/skills entries for skills an enabled Claude Code plugin
already ships, so they do not load twice (bare `brainstorming` + `superpowers:brainstorming`).
Symlinks are unlinked; real copies (npx skills add --copy, manual installs) are moved to
~/.claude/skills-dup-backup/<time>/ instead of deleted. Runs from any directory."""
import json, pathlib, shutil, time
h = pathlib.Path.home() / ".claude"
try:
    on = json.loads((h / "settings.json").read_text()).get("enabledPlugins", {})
    inst = json.loads((h / "plugins/installed_plugins.json").read_text())["plugins"]
except (OSError, ValueError, KeyError):
    raise SystemExit
names = {f.parent.name for k, v in inst.items() if on.get(k) for e in v
         for f in pathlib.Path(e["installPath"]).rglob("SKILL.md") if "node_modules" not in f.parts}
bak = h / "skills-dup-backup" / time.strftime("%Y%m%d-%H%M%S")
for d in (h / "skills", pathlib.Path(".claude/skills")):
    for l in (sorted(d.iterdir()) if d.is_dir() else []):
        if l.name not in names:
            continue
        if l.is_symlink():
            l.unlink(); print("removed dup:", l)
        elif (l / "SKILL.md").is_file():
            bak.mkdir(parents=True, exist_ok=True)
            shutil.move(str(l), str(bak / l.name)); print("moved dup copy:", l, "->", bak / l.name)
