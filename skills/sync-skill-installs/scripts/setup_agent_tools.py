#!/usr/bin/env python3
"""Install or repair context-mode + CodeGraph for every agent on this machine.

Idempotent: rerun any time (it is also the repair after a node/nvm upgrade,
because the absolute paths below are re-resolved on every run).

  1. context-mode: npm i -g if missing, then `context-mode setup --yes`
     (Claude Code, Codex, Gemini, Qwen, Copilot, ZCode, OpenCode, ... — whatever it detects).
  2. CodeGraph: official install.sh if missing, then `codegraph install -y --target auto`.
  3. codegraph-autoinit SessionStart hook -> ~/.local/bin, registered in Claude Code + Codex.
  4. Antigravity has no installer in either tool: add both MCP servers to its
     mcp_config.json (native ~/.gemini/antigravity, each T3 Code Antigravity provider home,
     plus the Windows-side one under WSL, which reaches WSL through wsl.exe).

Codex keeps a per-hook trust hash; a newly added hook waits for the user to approve it
in Codex (/hooks). This script never writes that hash.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
HERE = Path(__file__).resolve().parent
problems = []


def run(cmd, **kw):
    print("+", cmd if isinstance(cmd, str) else " ".join(cmd), flush=True)
    r = subprocess.run(cmd, shell=isinstance(cmd, str), text=True, capture_output=True, **kw)
    tail = (r.stdout + r.stderr).strip().splitlines()[-12:]
    print("\n".join("  " + l for l in tail))
    if r.returncode:
        problems.append(f"exit {r.returncode}: {cmd}")
    return r


def load_json(p):
    p = Path(p)
    if not p.exists() or not p.read_text().strip():
        return {}
    return json.loads(p.read_text())


def save_json(p, d):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        shutil.copy2(p, p.with_name(p.name + ".bak-agent-tools"))
    p.write_text(json.dumps(d, indent=2) + "\n")


# 1. context-mode
if not shutil.which("context-mode"):
    run(["npm", "i", "-g", "context-mode"])
if shutil.which("context-mode"):
    run(["context-mode", "setup", "--yes", "--no-color", "--quiet"])
else:
    problems.append("context-mode not on PATH after npm install")

# 2. CodeGraph
if not shutil.which("codegraph") and not (HOME / ".local/bin/codegraph").exists():
    run("curl -fsSL https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.sh | sh")
codegraph = shutil.which("codegraph") or str(HOME / ".local/bin/codegraph")
if Path(codegraph).exists():
    run([codegraph, "install", "-y", "--target", "auto"])
else:
    problems.append("codegraph missing after install.sh")

# 3. auto-index hook
hook = HOME / ".local/bin/codegraph-autoinit"
hook.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(HERE / "codegraph-autoinit.sh", hook)
hook.chmod(0o755)
entry = {"matcher": "startup", "hooks": [{"type": "command", "command": str(hook), "timeout": 10}]}
for cfg in (HOME / ".claude/settings.json", HOME / ".codex/hooks.json"):
    if not cfg.parent.exists():
        continue
    d = load_json(cfg)
    ss = d.setdefault("hooks", {}).setdefault("SessionStart", [])
    if any("codegraph-autoinit" in h.get("command", "") for e in ss for h in e.get("hooks", [])):
        print(f"= hook already in {cfg}")
        continue
    ss.append(entry)
    save_json(cfg, d)
    print(f"+ hook added to {cfg}")

# 4. Antigravity MCP config
node = shutil.which("node")
cm_cli = None
if node:
    root = subprocess.run(["npm", "root", "-g"], text=True, capture_output=True).stdout.strip()
    cand = Path(root) / "context-mode/cli.mjs"
    cm_cli = str(cand) if cand.exists() else None


def servers(wrap, with_codegraph=True):
    s = {"codegraph": {"command": codegraph, "args": ["serve", "--mcp"]}} if with_codegraph else {}
    if node and cm_cli:
        s["context-mode"] = {"command": node, "args": [cm_cli, "server"]}
    if wrap:  # Windows app -> WSL binaries
        s = {k: {"command": "wsl.exe", "args": ["-e", v["command"], *v["args"]]} for k, v in s.items()}
    return s


# (config, wrap in wsl.exe, add codegraph). Native ~/.gemini/antigravity: `codegraph install`
# already owns its codegraph entry (rewriting it would flip-flop every run).
targets = []
if (HOME / ".gemini/antigravity").is_dir():
    targets.append((HOME / ".gemini/antigravity/mcp_config.json", False, False))
# T3 Code's Antigravity provider keeps its own home per account
for prov in sorted((HOME / ".t3/userdata/providers/antigravity").glob("*/config")):
    targets.append((prov / "mcp_config.json", False, True))
if "microsoft" in os.uname().release.lower() and shutil.which("cmd.exe"):
    prof = subprocess.run(["cmd.exe", "/c", "echo %USERPROFILE%"], text=True,
                          capture_output=True, cwd="/mnt/c").stdout.strip()
    if prof:
        win = Path(subprocess.run(["wslpath", prof], text=True, capture_output=True).stdout.strip())
        if (win / ".gemini/antigravity").is_dir():
            targets.append((win / ".gemini/antigravity/mcp_config.json", True, True))
for cfg, wrap, with_cg in targets:
    d = load_json(cfg)
    want = servers(wrap, with_cg)
    if all(d.get("mcpServers", {}).get(k) == v for k, v in want.items()):
        print(f"= {cfg} up to date")
        continue
    d.setdefault("mcpServers", {}).update(want)
    save_json(cfg, d)
    print(f"+ {cfg}: {', '.join(want)}")

print("\nDONE" if not problems else "\nPROBLEMS:\n- " + "\n- ".join(problems))
print("Restart each agent. New Codex hooks need approval in Codex (/hooks).")
sys.exit(1 if problems else 0)
