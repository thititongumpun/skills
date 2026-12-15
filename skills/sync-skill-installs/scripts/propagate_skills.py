"""Share installed skills without replacing agent-specific copies or plugin versions."""
import json
import os
from pathlib import Path

from dedupe_claude_skills import claude_homes, plugin_skill_names


def link_skills(target, skills, native=()):
    target.mkdir(parents=True, exist_ok=True)
    added = 0
    for name, source in skills.items():
        destination = target / name
        if name in native or os.path.lexists(destination):
            continue
        destination.symlink_to(os.path.relpath(source, target), target_is_directory=True)
        added += 1
    available = sum(name in native or (target / name / "SKILL.md").is_file() for name in skills)
    print(f"{target}: {available}/{len(skills)} available, {added} linked")


def dedupe_codex(home, skills):
    codex = Path(os.environ.get("CODEX_HOME") or home / ".codex")
    config = codex / "config.toml"
    if not config.is_file():
        return
    try:
        import tomllib
    except ImportError:
        print("SKIP Codex duplicate check: Python 3.11+ required")
        return
    raw = config.read_text()
    start = "# BEGIN sync-skill-installs: Codex Superpowers"
    end = "# END sync-skill-installs: Codex Superpowers"
    unowned = raw
    if start in raw and end in raw:
        before, block = raw.split(start, 1)
        after = block.split(end, 1)[1]
        unowned = before.rstrip() + "\n" + after
    try:
        settings = tomllib.loads(unowned)
    except ValueError as error:
        print(f"SKIP Codex duplicate check: {error}")
        return
    native = set()
    if settings.get("plugins", {}).get("superpowers@openai-curated", {}).get("enabled"):
        cache = codex / "plugins/cache/openai-curated/superpowers"
        candidates = [p for p in cache.glob("*/skills") if p.is_dir()]
        if candidates:
            installed = max(candidates, key=lambda path: path.parent.stat().st_mtime)
            native = {path.parent.name for path in installed.glob("*/SKILL.md")}
    existing = settings.get("skills", {}).get("config", [])
    configured = {rule.get("path") for rule in existing}
    duplicates = sorted(
        str(skills[name] / "SKILL.md") for name in native & skills.keys()
        if str(skills[name] / "SKILL.md") not in configured
    )
    updated = unowned.rstrip() + "\n" if unowned != raw else raw
    if duplicates:
        blocks = "".join(
            f"\n[[skills.config]]\npath = {json.dumps(path, ensure_ascii=False)}\nenabled = false\n"
            for path in duplicates
        )
        updated = unowned.rstrip() + f"\n\n{start}\n" + blocks + end + "\n"
    if updated != raw:
        tomllib.loads(updated)
        config.write_text(updated)
    print(f"Codex: {len(duplicates)} duplicate entries managed by path")


def main():
    home = Path.home()
    shared = home / ".agents/skills"
    skills = {p.name: p for p in sorted(shared.glob("*")) if (p / "SKILL.md").is_file()}
    if not skills:
        print(f"SKIP: no skills in {shared}")
        return
    config = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    targets = [home / path for path in (
        ".gemini/skills", ".gemini/config/skills", ".cursor/skills",
        ".kiro/skills", ".zcode/skills", ".copilot/skills", ".qwen/skills", ".pi/agent/skills",
    )]
    targets += [config / "opencode/skills", config / "agents/skills"]
    targets = [target for target in targets if target.parent.is_dir() or (
        target == home / ".gemini/config/skills" and (home / ".gemini").is_dir()
    )]
    targets += [
        provider / "config/skills"
        for provider in (home / ".t3/userdata/providers/antigravity").glob("*")
        if provider.is_dir()
    ]
    for target in dict.fromkeys(target.resolve() for target in targets):
        link_skills(target, skills)
    for profile in claude_homes(home):
        link_skills(profile / "skills", skills, plugin_skill_names(profile))
    dedupe_codex(home, skills)


if __name__ == "__main__":
    main()
