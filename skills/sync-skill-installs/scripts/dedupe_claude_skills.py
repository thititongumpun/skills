#!/usr/bin/env python3
"""Remove standalone entries for skills an enabled Claude Code plugin
already ships, so they do not load twice (bare `brainstorming` + `superpowers:brainstorming`).
Symlinks are unlinked; real copies (npx skills add --copy, manual installs) are moved to
the profile's skills-dup-backup/<time>/ instead of deleted. Runs from any directory."""
import json
import os
from pathlib import Path
import shutil
import time


def active_claude_home(home):
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or home / ".claude").expanduser().resolve()


def claude_homes(home):
    candidates = (home / ".claude", home / ".claude-api", active_claude_home(home))
    return tuple(dict.fromkeys(path.resolve() for path in candidates if path.is_dir()))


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


def dedupe(folder, names, backup):
    for entry in sorted(folder.glob("*")):
        if entry.name not in names:
            continue
        if entry.is_symlink():
            entry.unlink()
            print("removed dup:", entry)
        elif (entry / "SKILL.md").is_file():
            backup.mkdir(parents=True, exist_ok=True)
            shutil.move(str(entry), str(backup / entry.name))
            print("moved dup copy:", entry, "->", backup)


def main():
    home = Path.home()
    claude = (home / ".claude").resolve()
    stamp = time.strftime("%Y%m%d-%H%M%S")
    for profile in claude_homes(home):
        dedupe(profile / "skills", plugin_skill_names(profile), profile / "skills-dup-backup" / stamp / "global")
    dedupe(Path(".claude/skills"), plugin_skill_names(claude), claude / "skills-dup-backup" / stamp / "project")


if __name__ == "__main__":
    main()
