#!/usr/bin/env python3
"""Inventory Claude Code configuration and annotate it with local transcript usage."""

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path


HOME = Path.home()
CLAUDE = Path(os.environ.get("CLAUDE_CONFIG_DIR") or HOME / ".claude").expanduser()
STATE = Path(os.environ.get("CLAUDE_CONFIG_DIR") or HOME).expanduser() / ".claude.json"
PROTECTED = {"claude-mem", "context-mode", "skills@thititongumpun", "codegraph", "trim-unused-agent-tools"}
CALL = re.compile(r'"name":"(?:Skill|Agent|Task)","input":(?=\{)')
SLASH = re.compile(r"<command-name>/?([A-Za-z0-9:_-]+)")
MCP = re.compile(r'"name":"mcp__([A-Za-z0-9_-]+?)__[^"]*","input":')  # a call; transcripts also hold tool schemas


def load(path):
    try:
        data = path.read_text()
    except FileNotFoundError:
        return {}
    except OSError as error:
        print(f"Cannot read {path}: {error.strerror}", file=sys.stderr)
        return {}
    try:
        value = json.loads(data)
    except ValueError:
        print(f"Invalid JSON in {path}", file=sys.stderr)
        return {}
    return value if isinstance(value, dict) else {}


def child_dirs(path):
    return sorted(path.iterdir()) if path.is_dir() else []


def called_names(transcript):
    """Skill and subagent names, wherever they sit among the call's inputs."""
    decoder = json.JSONDecoder()
    for match in CALL.finditer(transcript):
        try:
            args, _ = decoder.raw_decode(transcript, match.end())
        except ValueError:
            continue
        name = args.get("skill") or args.get("subagent_type")
        if isinstance(name, str):
            yield name


def usage_history(days):
    hits = defaultdict(lambda: (0, 0))
    cutoff = time.time() - days * 86400
    for path in (CLAUDE / "projects").rglob("*.jsonl"):
        try:
            modified = path.stat().st_mtime
            if modified < cutoff:
                continue
            transcript = path.read_text(errors="replace")
        except OSError:
            continue
        keys = ["call:" + name for name in called_names(transcript)]
        keys += ["call:" + name for name in SLASH.findall(transcript)]
        keys += ["mcp:" + name for name in MCP.findall(transcript)]
        for key in keys:
            count, last = hits[key]
            hits[key] = count + 1, max(last, modified)
    return hits


def is_protected(name, plugin):
    return any(item in PROTECTED or item.partition("@")[0] in PROTECTED
               for item in (name, plugin) if item)


def usage_row(hits, name, scope, source, key, *, enabled=True, project=None,
              plugin=None, passive=False, selectable=True, prefix=False):
    if prefix:
        matches = [value for call, value in hits.items() if any(
            call == k or call.startswith(k + ":") or k.startswith("mcp:") and call.startswith(k)
            for k in key)]
    else:
        matches = [hits.get(key, (0, 0))]
    calls = sum(count for count, _ in matches)
    last = max((date for _, date in matches), default=0)
    status = "off" if not enabled else (
        "passive" if passive and not calls else ("unused" if not calls else "low" if calls <= 2 else "used")
    )
    return {
        "name": name, "scope": scope, "source": str(source),
        "project": str(project) if project else None, "plugin": plugin,
        "calls": calls, "last": time.strftime("%Y-%m-%d", time.localtime(last)) if last else "-",
        "status": status, "enabled": enabled, "passive": passive,
        "selectable": selectable and enabled and not is_protected(name, plugin),
    }


def project_roots(state, installed):
    paths = {Path.cwd(), *(Path(path) for path in state.get("projects", {}))}
    paths.update(Path(record["projectPath"]) for records in installed.values()
                 for record in records if record.get("projectPath"))
    roots = set(paths)
    for path in paths:
        for parent in path.parents:
            if parent in {HOME, Path(parent.anchor)}:
                break
            if (parent / ".git").exists() or (parent / ".claude").is_dir() or (parent / ".mcp.json").is_file():
                roots.add(parent)
    return sorted(path for path in roots if path.is_absolute())


def mcp_key(name):
    return "mcp:" + re.sub(r"[^A-Za-z0-9_-]", "_", name)


def add_mcp(rows, hits, servers, scope, source, *, project=None, plugin=None,
            enabled=True, disabled=()):
    for name in servers:
        plugin_name = plugin.partition("@")[0] if plugin else None
        key = f"plugin_{plugin_name}_{name}" if plugin else name
        rows["mcp"].append(usage_row(
            hits, name, scope, source, mcp_key(key), enabled=enabled and name not in disabled,
            project=project, plugin=plugin, selectable=scope != "managed",
        ))


def add_skills(rows, hits, root, scope, overrides, *, project=None, plugin=None, enabled=True):
    files = [(path / "SKILL.md", path.name) for path in child_dirs(root / "skills")]
    if not plugin and scope != "synced":
        commands = root / "commands"
        files.extend((file, ":".join(file.relative_to(commands).with_suffix("").parts))
                     for file in commands.rglob("*.md"))
    for file, skill in files:
        if not file.is_file() or skill == "synced" or any(
            part.startswith(".") for part in file.relative_to(root).parts
        ):
            continue
        name = f"{plugin.partition('@')[0]}:{skill}" if plugin else skill
        row = usage_row(hits, name, scope, file, "call:" + name, project=project,
                        plugin=plugin, enabled=enabled and overrides.get(name) != "off",
                        selectable=scope != "managed")
        rows["skills"].append({**row, "link": file.is_symlink() or file.parent.is_symlink()})


def listed_plugins():
    """Augment the registry with built-in and account-synced plugins."""
    try:
        result = subprocess.run(["claude", "plugin", "list", "--json"], capture_output=True,
                                text=True, check=True, timeout=10)
        entries = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return []
    return [entry for entry in entries if entry["id"].endswith(("@builtin", "@synced"))]


def managed_directory():
    if sys.platform == "darwin":
        return Path("/Library/Application Support/ClaudeCode")
    if sys.platform == "win32":
        return Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "ClaudeCode"
    return Path("/etc/claude-code")


def inventory(days):
    hits = usage_history(days)
    state = load(STATE)
    installed = load(CLAUDE / "plugins/installed_plugins.json").get("plugins", {})
    roots = project_roots(state, installed)
    settings_path = CLAUDE / "settings.json"
    settings = load(settings_path)
    managed = managed_directory()
    managed_settings = load(managed / "managed-settings.json")
    rows = {"plugins": [], "skills": [], "mcp": [], "styles": []}
    user_overrides = settings.get("skillOverrides", {})
    admin_overrides = managed_settings.get("skillOverrides", {})
    global_overrides = {**user_overrides, **admin_overrides}
    configurations = [("user", None, settings_path, settings)]
    configurations.append(("managed", None, managed / "managed-settings.json", managed_settings))

    add_skills(rows, hits, CLAUDE, "user", global_overrides)
    synced_skills = CLAUDE / "skills/synced"
    for file in sorted(synced_skills.rglob("SKILL.md")):
        if any(part.startswith(".") for part in file.relative_to(synced_skills).parts):
            continue
        name = file.parent.name
        rows["skills"].append(usage_row(hits, name, "synced", file, "call:" + name,
                                        enabled=global_overrides.get(name) != "off"))
    add_skills(rows, hits, managed / ".claude", "managed", global_overrides)
    add_mcp(rows, hits, state.get("mcpServers", {}), "user", STATE)
    managed_mcp = managed / "managed-mcp.json"
    add_mcp(rows, hits, load(managed_mcp).get("mcpServers", {}), "managed", managed_mcp)

    project_overrides = {}
    for project in roots:
        shared_file = project / ".claude/settings.json"
        local_file = project / ".claude/settings.local.json"
        shared, local = ({}, {}) if project / ".claude" == CLAUDE else (load(shared_file), load(local_file))
        overrides = {**user_overrides, **shared.get("skillOverrides", {}),
                     **local.get("skillOverrides", {}), **admin_overrides}
        project_overrides[project] = overrides
        if project / ".claude" != CLAUDE:
            configurations.extend([("project", project, shared_file, shared),
                                   ("local", project, local_file, local)])
            add_skills(rows, hits, project / ".claude", "project", overrides, project=project)
        project_state = state.get("projects", {}).get(str(project), {})
        add_mcp(rows, hits, project_state.get("mcpServers", {}), "local", STATE, project=project,
                disabled=project_state.get("disabledMcpServers", []))
        config = project / ".mcp.json"
        rejected = set(shared.get("disabledMcpjsonServers", [])) | set(local.get("disabledMcpjsonServers", []))
        rejected.update(project_state.get("disabledMcpjsonServers", []))
        add_mcp(rows, hits, load(config).get("mcpServers", {}), "project", config,
                project=project, disabled=rejected)

    plugin_settings = {(scope, project, name): (path, cfg, on)
                       for scope, project, path, cfg in configurations
                       for name, on in cfg.get("enabledPlugins", {}).items()}
    for name, records in installed.items():
        for record in records:
            scope = record.get("scope", "user")
            project = Path(record["projectPath"]) if record.get("projectPath") else None
            plugin_settings.setdefault((scope, project, name),
                                       (CLAUDE / "plugins/installed_plugins.json", {}, False))
    for entry in listed_plugins():
        name = entry["id"]
        if any(key[2] == name for key in plugin_settings):
            continue
        scope = "builtin" if name.endswith("@builtin") else "synced"
        path = Path(entry["installPath"]) if entry.get("installPath") else settings_path
        plugin_settings[scope, None, name] = path, {}, bool(entry.get("enabled"))

    for (scope, project, full), (path, cfg, on) in plugin_settings.items():
        name = full.partition("@")[0]
        installs = installed.get(full, [])
        applicable = [record for record in installs if record.get("installPath") and
                      record.get("projectPath") == (str(project) if project else None)]
        applicable = applicable or [record for record in installs
                                    if record.get("installPath") and not record.get("projectPath")]
        root = Path(applicable[-1]["installPath"]) if applicable else None
        if scope == "synced" and path.is_dir():
            root = path
        passive = (bool(root and (root / "hooks/hooks.json").is_file())
                   or name in json.dumps(cfg.get("statusLine", {})))
        row = usage_row(
            hits, full, scope, path, ["call:" + name, f"mcp:plugin_{name}_"], enabled=bool(on),
            project=project, passive=passive, selectable=scope in {"user", "local", "project"},
            prefix=True,
        )
        rows["plugins"].append(row)
        if not root:
            continue
        overrides = project_overrides.get(project, global_overrides)
        add_skills(rows, hits, root, scope, overrides, project=project, plugin=full, enabled=bool(on))
        manifest = root / ".claude-plugin/plugin.json"
        metadata = load(manifest)
        row["desc"] = metadata.get("description", "")
        inline_servers = metadata.get("mcpServers") or {}
        if isinstance(inline_servers, str):
            manifest = root / inline_servers
            declared = load(manifest)
            inline_servers = declared.get("mcpServers", declared)
        add_mcp(rows, hits, inline_servers, scope, manifest, project=project, plugin=full, enabled=bool(on))
        mcp = root / ".mcp.json"
        extra = load(mcp)
        add_mcp(rows, hits, {key: value for key, value in extra.get("mcpServers", extra).items()
                            if key not in inline_servers},
                scope, mcp, project=project, plugin=full, enabled=bool(on))

    styles = {
        name: any(key.partition("@")[0] == name and on for key, on in settings.get("enabledPlugins", {}).items())
        for name in ("i-have-adhd", "ponytail", "andrej-karpathy-skills")
    }
    styles["caveman hooks"] = "caveman-proxy" in json.dumps(settings.get("hooks", {}))
    styles[f"outputStyle={settings.get('outputStyle', '-')}"] = "outputStyle" in settings
    for name, enabled in styles.items():
        base = name.split()[0].split("=")[0]
        rows["styles"].append(usage_row(hits, name, "user", settings_path,
                                       [f"call:{base}"], enabled=enabled, prefix=True))
    return {"days": days, "projects": [str(root) for root in roots], **rows}


def skill_description(path):
    try:
        text = path.read_text(errors="replace")
    except OSError:
        return ""
    match = re.search(r"^description:[ \t]*(?:[>|]-?[ \t]*\n)?\s*(.+)$", text, re.M)
    return match[1].strip()[:200] if match else ""


def disabled_items(data):
    out = []
    for row in data["plugins"]:
        if row["enabled"] or row["scope"] not in {"user", "local", "project"}:
            continue
        cwd = f"cd {shlex.quote(row['project'])} && " if row["project"] else ""
        out.append({"kind": "plugin", "name": row["name"], "scope": row["scope"],
                    "project": row["project"], "desc": row.get("desc", ""),
                    "restore": f"{cwd}claude plugin enable {shlex.quote(row['name'])} --scope {row['scope']}"})
    for path in child_dirs(CLAUDE / "skills-disabled"):
        destination = CLAUDE / "skills" / path.name
        out.append({"kind": "skill", "name": path.name, "scope": "user",
                    "desc": skill_description(path / "SKILL.md"),
                    "restore": f"mv {shlex.quote(str(path))} {shlex.quote(str(destination))}"})
    for folder, scope in (("mcp-removed", "user"), ("mcp-removed-local", "local")):
        for path in sorted((CLAUDE / folder).glob("*.json")):
            saved = load(path)
            name = saved.get("name", path.stem)
            project = saved.get("project")
            restore = None
            if scope == "user" or project and Path(project).is_dir():
                prefix = f"cd {shlex.quote(project)} && " if project else ""
                contents = f"jq -c .config {shlex.quote(str(path))}" if "config" in saved else f"cat {shlex.quote(str(path))}"
                restore = f'{prefix}claude mcp add-json --scope {scope} {shlex.quote(name)} "$({contents})"'
            out.append({"kind": "mcp", "name": name, "scope": scope, "project": project,
                        "desc": "Saved MCP configuration", "source": str(path), "restore": restore})
    return out


def list_rows(data):
    rank = {"unused": 0, "low": 1, "passive": 2, "used": 3, "off": 4}
    for kind, prefix in (("plugins", "P"), ("skills", "S"), ("mcp", "M"), ("styles", "R")):
        entries = sorted(data[kind], key=lambda row: (
            rank[row["status"]], row["calls"], row["name"], row["scope"], row["project"] or "",
        ))
        index = 0
        for row in entries:
            if row["selectable"]:
                index += 1
                row["id"] = f"{prefix}{index}"
            else:
                row["id"] = None
        data[kind] = entries


def markdown(data):
    def cell(value):
        return str(value or "—").replace("|", r"\|").replace("\n", " ")

    lines = [
        f"# Claude Code inventory · {data['days']} days",
        f"\nScanned {len(data['projects'])} known paths. Usage counts are estimates from local transcripts.",
        "Select an ID to turn off that entry. Entries without an ID are informational.",
        "\n| ID | Kind | Name | Scope | Project | Status | Calls | Last seen | Source |",
        "|---|---|---|---|---|---|---:|---|---|",
    ]
    for kind in ("plugins", "skills", "mcp", "styles"):
        for row in data[kind]:
            fields = (row["id"], kind, row["name"], row["scope"], row["project"], row["status"],
                      row["calls"], row["last"], row["plugin"] or row["source"])
            lines.append("| " + " | ".join(cell(v) if v != 0 else "0" for v in fields) + " |")
    backups = [row for row in data["saved"] if row.get("source")]
    if backups:
        lines.extend(["\n## Saved for restore", "\n| Kind | Name | Scope | Project | Backup |",
                      "|---|---|---|---|---|"])
        for row in backups:
            lines.append("| " + " | ".join(cell(row.get(k)) for k in
                                            ("kind", "name", "scope", "project", "source")) + " |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=90)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--report", type=Path, help="also write the same inventory as Markdown")
    parser.add_argument("--disabled", action="store_true", help="show disabled items and restore commands")
    args = parser.parse_args()
    if args.days < 1:
        parser.error("--days must be positive")
    data = inventory(args.days)
    saved = disabled_items(data)
    if args.disabled:
        if args.json:
            print(json.dumps(saved, indent=1, ensure_ascii=False))
        else:
            for row in saved:
                print(f"{row['kind']} {row['name']} · {row['scope']}\n  {row['restore'] or row['source']}")
        return
    data["saved"] = saved
    list_rows(data)
    if args.report:
        args.report.write_text(markdown(data))
    if args.json:
        print(json.dumps(data, indent=1, ensure_ascii=False))
    elif not args.report:
        print(markdown(data), end="")


if __name__ == "__main__":
    main()
