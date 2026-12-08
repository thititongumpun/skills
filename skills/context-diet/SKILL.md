---
name: context-diet
description: >-
  Use when the user wants to cut Claude Code token usage or context bloat by turning off plugins, skills or MCP servers they don't use, or by keeping only one or two response-style injectors. Scans usage, lists every candidate with call counts and last-used dates, and lets the user tick what to turn off and which styles to keep. Also use it to find and re-enable something turned off earlier: when the user can't remember whether a plugin, skill or MCP server exists, or a capability they need seems missing ("มีตัวไหนทำ X ได้ไหม", "เปิด X กลับ", "restore", "enable back"). Triggers include "context diet", /context-diet, "clear plugins", "ล้าง plugin", "ลด token", "context เยอะ", and "ปิดของที่ไม่ใช้".
---

# Context Diet

Every enabled plugin, skill and MCP server adds to the fixed context that is resent on every turn. That cost is usually far bigger than what output compressors (rtk, context-mode) save. Scan the usage, show it, let the user tick what goes, then apply only those picks. Every change can be undone.

## Restore mode (find something turned off, then turn it back on)

Use this when the user asks for something that isn't loaded, can't remember whether it exists, or asks to bring something back.

1. List everything that is off, with descriptions and restore commands: `python3 <skill-dir>/scripts/scan.py --disabled --json`. This covers disabled plugins, skills parked in `~/.claude/skills-disabled/`, and MCP servers saved in `~/.claude/mcp-removed/`.
2. Match the user's request against `name` and `desc`. Match by what the item does, not only by its exact name (for example, "draw a diagram" should find `excalidraw`).
3. Show the matches (`kind | name | what it does`). Ask with `AskUserQuestion` (`multiSelect: true`) which ones to bring back, with the best match first. If there is exactly one clear match and the user asked to enable it, run it without asking.
4. Run each pick's `restore` command. Tell the user that plugins, skills and MCP servers only load in a **new session**.
5. If nothing matches, say so. Then suggest the `find-skills` skill or the plugin marketplace instead.

## 1. Scan

```bash
python3 <skill-dir>/scripts/scan.py --days 90 --json
```

It returns four lists, each item with `calls` (in the window) and `last` (last-used date):

- `plugins`: enabled plugins. `passive` means it runs hooks or the status line without being called.
- `skills`: folders in `~/.claude/skills`. `link: true` means it is a symlink into `~/.agents/skills`.
- `mcp`: user-scope MCP servers in `~/.claude.json`.
- `styles`: response-style injectors that are on or off.

## 2. Show, then ask (Pass 1: what to turn off)

Show the user one table with every item from `plugins`, `skills` and `mcp`, columns `status | calls | last used | name`, sorted unused first. Mark the candidates with ☐: anything `unused` or `low`. Never offer these as candidates: `claude-mem`, `context-mode`, `skills@thititongumpun`, `codegraph`, or this skill.

Then ask with `AskUserQuestion` and `multiSelect: true`. One question per kind (Plugins / Skills / MCP), up to 4 options per question, with the least-used items first. Each option's label is the name. Its description is `<calls> calls · last <date>`, plus what is lost when it goes (read the plugin's or skill's description). When a kind has more than 4 candidates, make the first option `All N unused <kind>` and list the names in its description. Then ask a follow-up for the rest if the user wants to pick one by one. If AskUserQuestion is not available, print a numbered ☐ list and ask for the numbers.

Nothing ticked means nothing changes for that kind.

## 3. Ask (Pass 2: which styles to keep)

Take `styles` and the active output style. Ask one `multiSelect` question: "Which response styles do you want to keep?" Pre-mark the recommended picks by putting them first with "(Recommended)" in the label:

- **i-have-adhd**: shapes how answers read. Recommended.
- **ponytail**: keeps code changes minimal. Recommended.
- andrej-karpathy-skills: mostly the same as ponytail.
- caveman hooks: inject a task contract on every prompt. Turning them off also drops a local-proxy `ANTHROPIC_BASE_URL`.
- outputStyle (Concise and others): repeats i-have-adhd.

Anything currently on that the user did not keep gets turned off.

## 4. Apply only the picks

First back up: `cp ~/.claude/settings.json ~/.claude/settings.json.bak-$(date +%Y%m%d%H%M)`. Then apply each pick:

| Pick | Command | Undo |
|---|---|---|
| plugin | `claude plugin disable <name@market>` | `claude plugin enable <name@market>` |
| status-line plugin (e.g. claude-hud) | disable it as above, then `jq 'del(.statusLine)'` when `.statusLine.command` points into that plugin; disabling alone leaves the status line running | `claude plugin enable` plus restore the backup |
| skill | `mkdir -p ~/.claude/skills-disabled && mv ~/.claude/skills/<s> ~/.claude/skills-disabled/` | `mv ~/.claude/skills-disabled/<s> ~/.claude/skills/` |
| MCP server | `mkdir -p ~/.claude/mcp-removed && jq '.mcpServers["<n>"]' ~/.claude.json > ~/.claude/mcp-removed/<n>.json`, then `claude mcp remove <n> -s user` | Restore mode, or `claude mcp add-json -s user <n> "$(cat ~/.claude/mcp-removed/<n>.json)"` |
| style plugin | `claude plugin disable <name@market>` | `claude plugin enable <name@market>` |
| caveman hooks | jq below | restore the backup |
| outputStyle | `jq 'del(.outputStyle)'` on settings.json | restore the backup |

```bash
cd ~/.claude && jq '.hooks |= (with_entries(.value |= (map(.hooks |= map(select((.command // "") | test("caveman-proxy") | not))) | map(select(.hooks | length > 0)))) | with_entries(select(.value | length > 0)))
  | if (.env.ANTHROPIC_BASE_URL // "" | test("127\\.0\\.0\\.1|localhost")) then del(.env.ANTHROPIC_BASE_URL, .env._CLAUDE_CODE_ASSUME_FIRST_PARTY_BASE_URL) else . end' \
  settings.json > settings.json.tmp && jq -e . settings.json.tmp >/dev/null && mv settings.json.tmp settings.json
```

Before writing `settings.json`, check the result with `jq -e .`. Never write a file that fails that check.

## 5. Report

Show one table: what was turned off, its usage, and the undo command for each item. Name the backup file. Warn that `sync-skill-installs` may bring parked synced skills back. End with one next step: open a new session and run `/context` to compare, because changes only take effect in new sessions.
