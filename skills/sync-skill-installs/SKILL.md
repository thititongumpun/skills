---
name: sync-skill-installs
description: Install missing skill packs and sync installed skills across Codex, Claude Code, Gemini, Antigravity, and other configured agents. Also repair context-mode and CodeGraph, and report what each machine never uses. Use for syncing skills, setting up another machine, or after editing skills in this repo.
---

# Sync skill installs

Skills here live in three places that do not share files: `skills/` (source of
truth, tracked), `~/.agents/skills/` (global, for non-Claude agents), and
`.agents/skills/` (project-local, gitignored). Claude Code prefers enabled plugins for skills they already provide. Step 5
removes duplicate links and backs up duplicate copies in Claude discovery directories. Editing `skills/` alone changes nothing that any
agent actually loads.

**No clone of this repo on this machine** (VPS, Mac, …): run the machine-level steps
from the skill's own directory (the one holding this SKILL.md, e.g. the plugin cache),
from anywhere — inside a project, dedupe also cleans that project's `.claude/skills`:

```bash
D="<this skill dir>"
sh "$D/scripts/update_packs.sh"            # step 0: update installed packs and add missing maintained packs
python3 "$D/scripts/retire_renamed_skills.py"  # step 2b: move copies with an old name away
sh "$D/scripts/propagate_skills.sh"        # step 3: share global skills with configured agents
python3 "$D/scripts/dedupe_claude_skills.py"   # step 5
python3 "$D/scripts/setup_agent_tools.py"      # step 7: context-mode + CodeGraph
sh "$D/scripts/usage_report.sh"            # step 8: what this machine never uses
```

Skip only steps 1, 2, 4, 6 and the plugin release — they need `skills/`. Then restart
the agents. "Only removing duplicates" = just the dedupe line.

Inside the repo, run the whole thing, every time — a partial sync is how installs drift:

```bash
cd "$(git rev-parse --show-toplevel)"

# 0. every pack to latest first (all Claude Code plugins, npx skill packs). Before
#    step 2, which overlays this repo's local source, so unpushed edits here win over GitHub.
sh skills/sync-skill-installs/scripts/update_packs.sh

# 1. never ship build artifacts or scratch fixtures
find skills -name __pycache__ -type d -prune -exec rm -rf {} +

# 2. source -> global, source -> project (only the ones already installed there)
for s in skills/*/; do n=$(basename "$s"); rsync -a --delete --delete-excluded \
  --exclude='__pycache__' "$s" ~/.agents/skills/"$n"/; done
for d in .agents/skills/*/; do n=$(basename "$d"); [ -d "skills/$n" ] && rsync -a --delete --delete-excluded \
  --exclude='__pycache__' "skills/$n/" "$d"; done

# 2b. renamed skills: move the old-named copies to a backup folder
python3 skills/sync-skill-installs/scripts/retire_renamed_skills.py

# 3. global -> configured agents and T3 Antigravity providers
sh skills/sync-skill-installs/scripts/propagate_skills.sh

# 4. lock hashes follow the files
python3 - <<'PY'
import hashlib, json, pathlib
lock = pathlib.Path("skills-lock.json")
if lock.exists():
    d = json.loads(lock.read_text())
    for name, meta in d.get("skills", {}).items():
        f = pathlib.Path(meta["skillPath"])
        if f.exists():
            meta["computedHash"] = hashlib.sha256(f.read_bytes()).hexdigest()
    lock.write_text(json.dumps(d, indent=2) + "\n")
PY

# 5. remove standalone duplicates of skills supplied by enabled Claude plugins
python3 skills/sync-skill-installs/scripts/dedupe_claude_skills.py

# 6. prove it — all installs
for s in skills/*/; do n=$(basename "$s"); for dst in ~/.agents/skills/"$n" .agents/skills/"$n" ~/.t3/userdata/providers/antigravity/*/config/skills/"$n"; do
  [ -d "$dst" ] && { diff -rq "$s" "$dst/" >/dev/null || echo "DRIFT: $dst"; }; done; done

# 7. agent tools: context-mode + CodeGraph for every agent (idempotent; also the repair)
python3 skills/sync-skill-installs/scripts/setup_agent_tools.py

# 8. what this machine never uses, one report per Claude profile (changes nothing)
sh skills/sync-skill-installs/scripts/usage_report.sh
```

Then report which skills changed. `.agents/` and `skills-lock.json` are
gitignored, so nothing here belongs in a commit.

## Trim what this machine does not use

A sync adds packs, so end with the opposite question. Usage differs per machine and per
Claude profile, and the settings that turn a skill off do not travel between them, so
answer it on each one:

1. Step 8 writes one report per Claude profile on this machine.
2. Follow `context-diet` from its "ask" step with that profile's report. The
   user picks the IDs; a sync alone never turns anything off.
3. Apply the picks to that profile only (`CLAUDE_CONFIG_DIR` set to it), then name the
   other machines where this has not been done.

Little history on a new machine makes everything look unused. Say how many days of
transcripts the counts cover. The scan reads Claude Code only, not Codex or Gemini.

## Fresh machine bootstrap

From a checkout or the installed skill directory, run the machine-level
commands above. If this skill is missing, install it first with
`npx -y skills@latest add thititongumpun/skills -g -s sync-skill-installs -a codex -y`.
`update_packs.sh` updates installed global skills from every tracked source.
It installs missing packs from `thititongumpun/skills`, `obra/superpowers`,
`mattpocock/skills`, `DietrichGebert/ponytail`, `Leonxlnx/taste-skill`, and
`pbakaus/impeccable`, and uses `skills update -g --source <pack> --discover`
to install skills added upstream to those packs.
It also installs the private `thititongumpun/mfec-skills` pack (Claude plugin
`mfec-skills@thititongumpun-mfec` + npx copy for other agents) and discovers its
new skills when the machine has GitHub access. Without access it prints `SKIP` — run
`gh auth login && gh auth setup-git`, then rerun.

Codex reads `~/.agents/skills`. The propagation script collects skills from
`~/.agents/skills`, standalone installs in Claude profile `skills/` directories
(such as `impeccable`), and enabled non-MCP Claude Code plugins (such as
`taste-skill`, `i-have-adhd`, `watch`, or any future skill plugin), pruning
dangling symlinks and refreshing versioned plugin links automatically. It links
missing skills into configured discovery directories for Gemini CLI
(`~/.gemini/skills`), Antigravity (`~/.gemini/config/skills`), T3 Antigravity,
Claude Code, OpenCode, Cursor, Kiro, Zcode, Copilot, Qwen, Pi, and (for skills
outside `~/.agents/skills`) Codex (`~/.codex/skills`). For Claude Code,
it syncs each existing profile at `~/.claude`, `~/.claude-api`, and the directory
set by `CLAUDE_CONFIG_DIR`, skipping skills supplied by that profile's enabled
plugins (matching both folder name and frontmatter `name`) and skills the user
parked in that profile's `skills-disabled/`. The sync preserves
existing provider-local skills, with the duplicate cleanup in step 5. Codex uses local
Superpowers skills from `~/.agents/skills`. Sync never disables local copies
based on plugin cache contents. With Python 3.11+ it removes the old marked
Superpowers exclusion block, preserving manual rules and plugin settings.
To avoid duplicate entries, disable the Codex Superpowers plugin once local
copies are installed. Restart the agents and check skill discovery in the ones you use.

## Agent tools (context-mode + CodeGraph)

`scripts/setup_agent_tools.py` runs standalone too (`python3 <this skill dir>/scripts/setup_agent_tools.py`,
no repo needed) and is safe to rerun:

- **context-mode**: `npm i -g context-mode` if missing, then `context-mode setup --yes`
  (configures every agent it detects; skipped agents = binary not on PATH).
- **CodeGraph**: official `install.sh` if missing, then `codegraph install -y --target auto`.
  A CodeGraph block already in `CLAUDE.md`, `AGENTS.md` and the like keeps its text; delete the block to get the current default.
- **Auto-index**: copies `scripts/codegraph-autoinit.sh` to `~/.local/bin/codegraph-autoinit`
  and registers it as a `startup` SessionStart hook in Claude Code and Codex. It runs
  `codegraph init` in the background for a large git repo (500 or more tracked files;
  `CODEGRAPH_MIN_FILES` changes that) with no `.codegraph/` (never `$HOME`, `/`, `/mnt/*`); the `codegraph_*` tools appear from the next session.
- **Antigravity** (no installer in either tool): adds context-mode to
  `~/.gemini/antigravity/mcp_config.json`, both servers to each T3 Code Antigravity provider
  home, and on WSL adds both servers to the Windows-side
  `%USERPROFILE%\.gemini\antigravity\mcp_config.json` via `wsl.exe -e <abs path>`.
  Paths are re-resolved each run, so rerun after an nvm/node change.
- **Bounded search defaults**: installs `rg` (`ripgrep`, brew on macOS / musl binary to
  `~/.local/bin/rg` on Linux) if missing, excludes `rg`/`grep`/`cat`/`head`/`tail` from
  `rtk` hook rewrites (fixing `rtk grep -l` breakage and lossy double-filtering), tightens
  `rtk` grep limits (`25` max / `5` per file) and `ignore_dirs`, and upserts the 4 KB-calibrated
  `<!-- BOUNDED_SEARCH_START -->` rule in `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, and
  `~/.gemini/GEMINI.md`. In Claude Code the plugin's `hooks/read-range.py` (PreToolUse on
  `Read`) also adds `offset: 1` to a `Read` with no range on a file up to 16,384 B, so
  `context-mode` returns it whole; it reaches a session only after the plugin update below.
- **400k auto-compact default**: resets stale `>400k` `autoCompactWindow` (or
  `CLAUDE_CODE_AUTO_COMPACT_WINDOW`) overrides in Claude Code profile `settings.json`
  files back to `"auto"` (Claude Code's 400k default).

Report the PASS/SKIPPED table and any `PROBLEMS`. Tell the user: restart every agent;
a new Codex hook waits for approval in Codex (`/hooks`) — never write its trust hash.
Antigravity gets MCP tools only, no hooks.

MCP reaches the Antigravity app and each T3 Antigravity
provider home (`~/.t3/userdata/providers/antigravity/*/config/mcp_config.json`). Gemini CLI
MCP/hooks need the `gemini` binary on PATH — until then context-mode reports it SKIPPED.

## Claude Code plugin

The plugin (`skills@thititongumpun`) installs from GitHub, not from this
working tree, so it only picks up what is pushed. Skip this part when the
`claude` CLI is missing or the plugin is not installed
(`claude plugin list | grep -q skills@thititongumpun`).

1. A skill changed since the last plugin release → bump `version` in
   `.claude-plugin/plugin.json` (patch for edits, minor for a new skill);
   the plugin updater compares versions, so an unbumped push is not picked up.
2. Unpushed commits (`git status -sb` shows `ahead`) → the plugin would
   get the old copy. Commit and push only when the user asked for it;
   otherwise stop here and say the plugin is behind until they push.
3. Then:

```bash
claude plugin marketplace update thititongumpun
claude plugin update skills@thititongumpun   # expect "updated from X to Y"; "already at" = version not bumped
```

Tell the user to restart Claude Code — the plugin loads at startup.

## Before you sync

- **Only `assets/` files the skill needs.** A customer deck or a test fixture
  parked in `skills/<name>/assets/` gets copied into both installs and
  re-copied on every sync. Keep fixtures in a scratch directory.
- **Deleting from `skills/` is not enough.** The installed copies keep the
  file until a `--delete` rsync runs. That is what this skill is for.
- **A rename is two renames.** `skills/old` → `skills/new` leaves
  `~/.agents/skills/old`, `.agents/skills/old`, and the
  plugin's old copy until the next plugin release. Remove the old directory
  in every install, then bump and update the plugin. Add the pair to `RENAMED` in
  `scripts/retire_renamed_skills.py` so the other machines clean up on their next sync.
- **The skill registry is read at session start.** A renamed or new skill does
  not appear in this session — say so, and tell the user to `/clear` or
  restart.
