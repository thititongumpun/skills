---
name: trim-unused-agent-tools
description: >-
  Inventory Claude Code plugins, skills, MCP servers, and response styles across
  user and known project scopes. Show usage and let the user select entries to
  disable, or find and restore a disabled capability. Formerly context-diet.
---

# Context Diet

## Scan and ask

1. Run `python3 <skill-dir>/scripts/scan.py --days 90 --json --report <report.md>` and save stdout as a private JSON snapshot. The Markdown and JSON share the same selection IDs.
2. List every selectable ID and name in chat, grouped by kind and scope. Link the full report for usage, dates, and informational rows. The scanner reads on-disk Claude Code configuration for the current and known projects, including local MCP settings in `~/.claude.json`, shared `.mcp.json`, plugin contents, and available local managed declarations. Session-only servers and account connectors with no local configuration require inspection in the affected session's `/mcp` panel. Counts and last-seen dates are estimates from local Claude Code transcripts. Names used in multiple scopes can share a count.
3. Ask which IDs to disable. Show the name, scope, and project for each option. A used entry can be selected. Entries without an ID are informational. For a large list, accept comma-separated IDs from the report. Keep the snapshot for the reply. Empty selection changes nothing. Styles use the same explicit opt-in to change as other entries.

## Apply the selected IDs

Resolve every ID against the shown snapshot. Recheck the current source and target scope before applying. Back up the affected files or exact entries privately, then apply only the selected changes. Validate edited JSON and rescan each target to verify the change.

| Entry | Action |
|---|---|
| Plugin | Use `claude plugin disable <id> --scope <user\|local\|project>` from the listed project when applicable. If a selected plugin owns the configured status line, remove that status-line setting after backing it up. |
| Skill | Set its exact name to `"off"` under `skillOverrides` in the user's settings or the listed project's `.claude/settings.local.json`. Use the namespaced name for plugin skills. Preserve the prior override for undo. For Claude Code versions without `skillOverrides`, park a standalone skill with its source path recorded. |
| User or local MCP | Back up the exact entry, then use `claude mcp remove <name> --scope <user\|local>` from the listed project when applicable. If the local project's directory no longer exists, remove only that project's named entry from `~/.claude.json` (`$CLAUDE_CONFIG_DIR/.claude.json` when that is set). Save a JSON object containing `name`, `project` (absolute path for local), and `config` (the unchanged server entry) in `~/.claude/mcp-removed/` for user or `~/.claude/mcp-removed-local/` for local. Use a unique filename and private permissions. |
| Shared project MCP | Add its name to `disabledMcpjsonServers` in that project's `.claude/settings.local.json`. Leave the shared `.mcp.json` in place for teammates. |
| Plugin MCP | Use the server's toggle in `/mcp` for the requested project. A user-scope plugin can provide a server to several projects. Confirm the project before applying a project-specific toggle. |
| Response style | Disable the exact style plugin or remove its setting. For `caveman hooks`, remove only hooks whose command contains `caveman-proxy`. If `ANTHROPIC_BASE_URL` points to that local proxy, remove it and `_CLAUDE_CODE_ASSUME_FIRST_PARTY_BASE_URL` together. |

## Restore

Run `python3 <skill-dir>/scripts/scan.py --disabled --json` for disabled plugins and parked backups. Use the full inventory for entries that are off in settings, such as a skill override or a rejected project MCP. Match by name or purpose and show the scope before restoring. An explicit request to enable one unambiguous entry authorizes that restore. For a scope-less legacy backup, identify its original project before restoring it.

Report the affected entries, their backup locations, and undo instructions. Ask the user to start a new Claude Code session and run `/context` to compare.
