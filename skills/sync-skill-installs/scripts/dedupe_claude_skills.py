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


def frontmatter_name(skill_md):
    try:
        lines = skill_md.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return None
    if not lines or lines[0].strip() != "---":
        return None
    for line in lines[1:40]:
        s = line.strip()
        if s == "---":
            break
        if s.startswith("name:"):
            val = s.split(":", 1)[1].strip().strip("\"'")
            return val or None
    return None


def plugin_has_mcp(install_path):
    if (install_path / ".mcp.json").is_file():
        return True
    pjson = install_path / ".claude-plugin/plugin.json"
    if pjson.is_file():
        try:
            if json.loads(pjson.read_text()).get("mcpServers"):
                return True
        except (OSError, ValueError):
            pass
    return False


def _declared_skill_paths(entry, root):
    declared = (entry.get("entryDeclarations") or {}).get("skills")
    if not declared:
        pjson = root / ".claude-plugin/plugin.json"
        if pjson.is_file():
            try:
                declared = json.loads(pjson.read_text()).get("skills")
            except (OSError, ValueError):
                declared = None
    if isinstance(declared, list) and declared:
        files = []
        for rel in declared:
            skill_md = (root / rel / "SKILL.md").resolve()
            if skill_md.is_file():
                files.append(skill_md)
        return files
    skills_dir = root / "skills"
    if skills_dir.is_dir():
        return sorted(f for f in skills_dir.rglob("SKILL.md") if "node_modules" not in f.parts)
    return sorted(
        f for f in root.rglob("SKILL.md")
        if "node_modules" not in f.parts and not any(part.startswith(".") for part in f.relative_to(root).parts)
    )


def enabled_plugin_skills(home, include_mcp=True):
    """Map skill name (frontmatter name or folder name) -> skill dir for enabled Claude plugins."""
    try:
        enabled = json.loads((home / "settings.json").read_text()).get("enabledPlugins", {})
        plugins = json.loads((home / "plugins/installed_plugins.json").read_text())["plugins"]
    except (OSError, ValueError, KeyError):
        return {}
    found = {}
    for key, installs in sorted(plugins.items()):
        if not enabled.get(key):
            continue
        for entry in installs:
            root = Path(entry["installPath"])
            if not root.is_dir() or (not include_mcp and plugin_has_mcp(root)):
                continue
            for file in _declared_skill_paths(entry, root):
                name = frontmatter_name(file) or file.parent.name
                found.setdefault(name, file.parent)
    return found


def plugin_skill_names(home):
    try:
        enabled = json.loads((home / "settings.json").read_text()).get("enabledPlugins", {})
        plugins = json.loads((home / "plugins/installed_plugins.json").read_text())["plugins"]
    except (OSError, ValueError, KeyError):
        return set()
    names = set()
    for key, installs in plugins.items():
        if not enabled.get(key):
            continue
        for entry in installs:
            root = Path(entry["installPath"])
            if not root.is_dir():
                continue
            for file in _declared_skill_paths(entry, root):
                names.add(file.parent.name)
                fm_name = frontmatter_name(file)
                if fm_name:
                    names.add(fm_name)
    return names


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
