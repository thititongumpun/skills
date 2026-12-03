#!/usr/bin/env python3
"""Remove ~/.claude/skills and ./.claude/skills entries for skills an enabled Claude Code plugin
already ships, so they do not load twice (bare `brainstorming` + `superpowers:brainstorming`).
Symlinks are unlinked; real copies (npx skills add --copy, manual installs) are moved to
~/.claude/skills-dup-backup/<time>/ instead of deleted. Runs from any directory."""
import json
from pathlib import Path
import shutil
import time


def plugin_skill_names(home):
    try:
        enabled = json.loads((home / "settings.json").read_text()).get("enabledPlugins", {})
        plugins = json.loads((home / "plugins/installed_plugins.json").read_text())["plugins"]
    except (OSError, ValueError, KeyError):
        return set()
    return {
        file.parent.name
        for key, installs in plugins.items() if enabled.get(key)
        for entry in installs
        for file in Path(entry["installPath"]).rglob("SKILL.md")
        if "node_modules" not in file.parts
    }


def main():
    claude = Path.home() / ".claude"
    names = plugin_skill_names(claude)
    backup = claude / "skills-dup-backup" / time.strftime("%Y%m%d-%H%M%S")
    for folder in (claude / "skills", Path(".claude/skills")):
        for entry in sorted(folder.glob("*")):
            if entry.name not in names:
                continue
            if entry.is_symlink():
                entry.unlink()
                print("removed dup:", entry)
            elif (entry / "SKILL.md").is_file():
                backup.mkdir(parents=True, exist_ok=True)
                destination = backup / ("global" if folder.is_absolute() else "project")
                destination.mkdir(exist_ok=True)
                shutil.move(str(entry), str(destination / entry.name))
                print("moved dup copy:", entry, "->", destination)


if __name__ == "__main__":
    main()
