"""Share installed skills without replacing agent-specific copies or plugin versions."""
import json
import os
from pathlib import Path

from dedupe_claude_skills import claude_homes, enabled_plugin_skills, frontmatter_name, plugin_skill_names


def link_skills(target, skills, native=()):
    target.mkdir(parents=True, exist_ok=True)
    # Prune dangling symlinks left behind by removed skills or old plugin versions.
    pruned = 0
    for entry in target.iterdir():
        if entry.is_symlink() and not entry.exists():
            entry.unlink()
            pruned += 1
    added = 0
    for name, source in skills.items():
        destination = target / name
        if name in native:
            continue
        if os.path.lexists(destination):
            if destination.is_symlink() and destination.resolve() != source.resolve():
                destination.unlink()
            else:
                continue
        destination.symlink_to(os.path.relpath(source, target), target_is_directory=True)
        added += 1
    available = sum(name in native or (target / name / "SKILL.md").is_file() for name in skills)
    extra = f", {pruned} pruned" if pruned else ""
    print(f"{target}: {available}/{len(skills)} available, {added} linked{extra}")


def codex_plugin_skill_names(codex, settings):
    native = set()
    for key, cfg in settings.get("plugins", {}).items():
        if not isinstance(cfg, dict) or not cfg.get("enabled") or "@" not in key:
            continue
        plugin_name, marketplace = key.split("@", 1)
        for market_dir in (marketplace, f"{marketplace}-remote"):
            cache = codex / "plugins/cache" / market_dir / plugin_name
            candidates = [p for p in cache.glob("*/skills") if p.is_dir()]
            if candidates:
                installed = max(candidates, key=lambda path: path.parent.stat().st_mtime)
                for skill_md in installed.glob("*/SKILL.md"):
                    native.add(skill_md.parent.name)
                    fm_name = frontmatter_name(skill_md)
                    if fm_name:
                        native.add(fm_name)
    return native


def dedupe_codex(home, skills, extra_skills):
    codex = Path(os.environ.get("CODEX_HOME") or home / ".codex")
    config = codex / "config.toml"
    settings = {}
    if config.is_file():
        try:
            import tomllib
        except ImportError:
            print("SKIP Codex duplicate check: Python 3.11+ required")
            tomllib = None
        if tomllib is not None:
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
                settings = {}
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
    # Codex reads ~/.agents/skills natively; link only extra skills not in ~/.agents/skills.
    if codex.is_dir():
        codex_native = codex_plugin_skill_names(codex, settings)
        codex_skills_dir = codex / "skills"
        if codex_skills_dir.is_dir():
            for name in set(skills) | codex_native:
                dup = codex_skills_dir / name
                if dup.is_symlink():
                    dup.unlink()
        if extra_skills:
            link_skills(codex_skills_dir, extra_skills, codex_native)


def discover_skills(home):
    shared = home / ".agents/skills"
    shared_skills = {p.name: p for p in sorted(shared.glob("*")) if (p / "SKILL.md").is_file()}
    extra_skills = {}
    for profile in claude_homes(home):
        skills_dir = profile / "skills"
        if skills_dir.is_dir():
            for p in sorted(skills_dir.glob("*")):
                if p.name.startswith(".") or p.is_symlink() or not (p / "SKILL.md").is_file():
                    continue
                if p.name not in shared_skills:
                    extra_skills.setdefault(p.name, p)
        for name, path in enabled_plugin_skills(profile, include_mcp=False).items():
            if name not in shared_skills:
                extra_skills.setdefault(name, path)
    return shared_skills, extra_skills


def main():
    home = Path.home()
    shared_skills, extra_skills = discover_skills(home)
    all_skills = {**extra_skills, **shared_skills}
    if not all_skills:
        print(f"SKIP: no skills in {home / '.agents/skills'}")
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
        link_skills(target, all_skills)
    for profile in claude_homes(home):
        link_skills(profile / "skills", all_skills, plugin_skill_names(profile))
    dedupe_codex(home, shared_skills, extra_skills)


if __name__ == "__main__":
    main()
