#!/usr/bin/env python3
"""Install or repair context-mode, CodeGraph, ripgrep, rtk limits, and global search rules.

Idempotent: rerun any time (it is also the repair after a node/nvm upgrade,
because the absolute paths below are re-resolved on every run).

  1. context-mode: npm i -g if missing, then `context-mode setup --yes`
     (Claude Code, Codex, Gemini, Qwen, Copilot, ZCode, OpenCode, ... — whatever it detects).
  2. CodeGraph: official install.sh if missing, then `codegraph install -y --target auto`.
     A CodeGraph block already in an instruction file keeps its text; delete the block to get the current default.
  3. codegraph-autoinit SessionStart hook -> ~/.local/bin, registered in Claude Code + Codex.
  4. Antigravity has no installer in either tool: add both MCP servers to its
     mcp_config.json (native ~/.gemini/antigravity, each T3 Code Antigravity provider home,
     plus the Windows-side one under WSL, which reaches WSL through wsl.exe).
  5. ripgrep (rg): brew on macOS or official musl tarball -> ~/.local/bin/rg on Linux.
  6. rtk config: exclude rg/grep/cat/head/tail from hook rewrites, tighten grep limits and ignore_dirs.
  7. Global agent instructions (CLAUDE.md / AGENTS.md / GEMINI.md): upsert 4 KB-calibrated Bounded search block.
     (Claude Code also gets the plugin's hooks/read-range.py, which adds offset=1 to a Read with no range.)
  8. Claude Code profiles: reset >400k autoCompactWindow overrides back to "auto" (400k default).

Codex keeps a per-hook trust hash; a newly added hook waits for the user to approve it
in Codex (/hooks). This script never writes that hash.
"""
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

HOME = Path.home()
HERE = Path(__file__).resolve().parent
problems = []
backed_up = set()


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


def backup(p):
    """Keep the file as it was before this run, even when a later step edits it again."""
    if p.exists() and p not in backed_up:
        shutil.copy2(p, p.with_name(p.name + ".bak-agent-tools"))
    backed_up.add(p)


def save_json(p, d):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    backup(p)
    p.write_text(json.dumps(d, indent=2) + "\n")


# 1. context-mode
if not shutil.which("context-mode"):
    run(["npm", "i", "-g", "context-mode"])
if shutil.which("context-mode"):
    run(["context-mode", "setup", "--yes", "--no-color", "--quiet"])
else:
    problems.append("context-mode not on PATH after npm install")

# 2. CodeGraph
def codegraph_texts():
    """Instruction files of any agent that already hold a CodeGraph block, with their content."""
    homes = [os.environ.get(name) for name in (
        "CLAUDE_CONFIG_DIR", "CODEX_HOME", "QWEN_HOME", "GROK_HOME", "PI_CODING_AGENT_DIR")]
    config = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config")
    found = {}
    for home in [*HOME.glob(".*"), *config.glob("*"), *(Path(h).expanduser() for h in homes if h)]:
        for pattern in ("*.md", "agent/*.md", "rules/*.md"):
            for md in home.glob(pattern):
                try:
                    text = md.read_bytes()
                except OSError:
                    continue
                if re.search(rb"(?m)^[ \t]*<!-- CODEGRAPH_START -->", text):
                    found[md] = text
    return found


if not shutil.which("codegraph") and not (HOME / ".local/bin/codegraph").exists():
    run("curl -fsSL https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.sh | sh")
codegraph = shutil.which("codegraph") or str(HOME / ".local/bin/codegraph")
if Path(codegraph).exists():
    own_texts = codegraph_texts()
    run([codegraph, "install", "-y", "--target", "auto"])
    for md, text in own_texts.items():
        if md.read_bytes() != text:
            md.write_bytes(text)
            print(f"= {md}: kept its own CodeGraph text")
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

# 5. ripgrep (rg) — keeps grep and `rtk grep` honoring .gitignore and skipping .git
rg_bin = shutil.which("rg") or (str(HOME / ".local/bin/rg") if (HOME / ".local/bin/rg").exists() else None)
if rg_bin:
    print(f"= rg already installed ({rg_bin})")
else:
    sys_name = platform.system().lower()
    arch = platform.machine().lower()
    if sys_name == "darwin" and shutil.which("brew"):
        run(["brew", "install", "ripgrep"])
    elif sys_name == "linux" and arch in ("x86_64", "amd64", "aarch64", "arm64"):
        target_triple = "x86_64-unknown-linux-musl" if arch in ("x86_64", "amd64") else "aarch64-unknown-linux-musl"
        try:
            req = urllib.request.Request(
                "https://api.github.com/repos/BurntSushi/ripgrep/releases/latest",
                headers={"User-Agent": "setup-agent-tools"},
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                tag = json.loads(resp.read().decode())["tag_name"]
            url = f"https://github.com/BurntSushi/ripgrep/releases/download/{tag}/ripgrep-{tag}-{target_triple}.tar.gz"
            with tempfile.TemporaryDirectory() as td:
                tgz = Path(td) / "rg.tar.gz"
                urllib.request.urlretrieve(url, tgz)
                with tarfile.open(tgz, "r:gz") as tf:
                    member = next(m for m in tf.getmembers() if m.name.endswith("/rg"))
                    dst = HOME / ".local/bin/rg"
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    with tf.extractfile(member) as src, open(dst, "wb") as out:
                        shutil.copyfileobj(src, out)
                    dst.chmod(0o755)
            print(f"+ rg {tag} installed to {HOME / '.local/bin/rg'}")
        except Exception as exc:
            problems.append(f"rg install failed: {exc}")
    else:
        print(f"SKIP rg: unsupported platform {sys_name}/{arch} (install ripgrep manually)")

# 6. rtk config — cap grep output and ignore generated/index directories
rtk_bin = shutil.which("rtk") or (str(HOME / ".local/bin/rtk") if (HOME / ".local/bin/rtk").exists() else None)
if rtk_bin:
    def find_rtk_cfg():
        r = subprocess.run([rtk_bin, "config"], text=True, capture_output=True)
        m = re.search(r"^Config:\s*(.+)$", r.stdout, re.MULTILINE)
        return Path(m.group(1).strip()) if m else (HOME / ".config/rtk/config.toml")

    rtk_cfg = find_rtk_cfg()
    if not rtk_cfg.exists():
        run([rtk_bin, "config", "--create"])
        rtk_cfg = find_rtk_cfg()
    if rtk_cfg.exists():
        text = rtk_cfg.read_text()
        updated = text
        extra_ignores = [".codegraph", ".code-review-graph", "dist", "build", ".next"]

        def patch_ignore_dirs(match):
            body = match.group(1)
            missing = [d for d in extra_ignores if f'"{d}"' not in body]
            if not missing:
                return match.group(0)
            # In front, so it does not matter whether the last entry ends with a comma.
            ins = "".join(f'\n    "{d}",' for d in missing)
            return f"ignore_dirs = [{ins}{body if body[:1].isspace() else ' ' + body}]"

        updated = re.sub(r"ignore_dirs\s*=\s*\[([^\]]*)\]", patch_ignore_dirs, updated, count=1)

        def cap_limit(key, cap):
            def _sub(match):
                val = int(match.group(1))
                return f"{key} = {min(val, cap)}"
            return lambda s: re.sub(rf"(?m)^{key}\s*=\s*(\d+)\s*$", _sub, s)

        updated = cap_limit("grep_max_results", 25)(updated)
        updated = cap_limit("grep_max_per_file", 5)(updated)

        # Exclude search/read commands that rtk grep/read break or double-filter
        # (rtk grep parses -l as --max-len and rejects rg flags; rtk read causes lossy indexing under context-mode).
        want_excludes = ["rg", "grep", "cat", "head", "tail"]

        def patch_exclude_commands(match):
            body = match.group(1)
            missing = [c for c in want_excludes if f'"{c}"' not in body and f"'{c}'" not in body]
            if not missing:
                return match.group(0)
            return "exclude_commands = [" + "".join(f'"{c}", ' for c in missing) + body + "]"

        if re.search(r"(?m)^exclude_commands\s*=\s*\[[^\]]*\]", updated):
            updated = re.sub(r"(?m)^exclude_commands\s*=\s*\[([^\]]*)\]", patch_exclude_commands, updated, count=1)
        elif re.search(r"(?m)^\[hooks\]\s*$", updated):
            excl_line = "exclude_commands = [" + ", ".join(f'"{c}"' for c in want_excludes) + "]"
            updated = re.sub(r"(?m)^(\[hooks\]\s*)$", rf"\1\n{excl_line}", updated, count=1)
        else:
            excl_line = "exclude_commands = [" + ", ".join(f'"{c}"' for c in want_excludes) + "]"
            updated = updated.rstrip() + f"\n\n[hooks]\n{excl_line}\n"

        if updated != text:
            backup(rtk_cfg)
            rtk_cfg.write_text(updated)
            print(f"+ {rtk_cfg}: updated exclude_commands, grep limits, and ignore_dirs")
        else:
            print(f"= {rtk_cfg} up to date")
    else:
        print(f"= {rtk_cfg} not found, skipping rtk tuning")
else:
    print("= rtk not installed, skipping rtk tuning")

# 7. Global agent instructions — upsert 4 KB-calibrated Bounded search rule
BOUNDED_SEARCH_BLOCK = """<!-- BOUNDED_SEARCH_START -->
## Bounded search

`context-mode` cuts any Bash, Grep or MCP result over 4,096 bytes (you get a fragment and pay a second call).

- Read a file with `Read`, never with Bash `cat`/`sed -n`/`awk`/`head` and never by dumping it through `ctx_execute`. A `Read` with `offset` or `limit` is never cut: pass `offset: 1` to get the whole file in one call. A `Read` with neither is cut over 4,096 B and refused over 16,384 B. Use CodeGraph first when `.codegraph/` exists. Without a Read tool, print at most 40 lines per call.
- One command per Bash call. Never chain with `;` or `&&`: the outputs add up against the cap. Run independent lookups as parallel tool calls.
- Text search: `rg -l PATTERN PATH` first, then `rg -n --max-columns=100 -m 5 PATTERN PATH | head -n 30`. No `-A/-B/-C` in Bash; open hits with `Read`.
- Output you cannot bound (logs, diffs, test runs): run it in `ctx_execute` and print only the answer.
- On `"Cut, N B"`: the output is stored. Call the suggested `ctx_search`; never rerun the command.
<!-- BOUNDED_SEARCH_END -->"""

instruction_files = []
for parent, filename in (
    (HOME / ".claude", "CLAUDE.md"),
    (HOME / ".claude-api", "CLAUDE.md"),
    (HOME / ".codex", "AGENTS.md"),
    (HOME / ".gemini", "GEMINI.md"),
):
    if parent.is_dir():
        instruction_files.append(parent / filename)
if os.environ.get("CLAUDE_CONFIG_DIR"):
    cc_dir = Path(os.environ["CLAUDE_CONFIG_DIR"])
    if cc_dir.is_dir():
        instruction_files.append(cc_dir / "CLAUDE.md")

seen_files = set()
for md in instruction_files:
    key = str(md.resolve())
    if key in seen_files:
        continue
    seen_files.add(key)
    old = md.read_text() if md.exists() else ""
    if "<!-- BOUNDED_SEARCH_START -->" in old and "<!-- BOUNDED_SEARCH_END -->" in old:
        new = re.sub(
            r"<!-- BOUNDED_SEARCH_START -->.*?<!-- BOUNDED_SEARCH_END -->",
            BOUNDED_SEARCH_BLOCK,
            old,
            count=1,
            flags=re.DOTALL,
        )
    elif re.search(r"(?m)^## Bounded search\s*$", old):
        new = re.sub(
            r"(?ms)^## Bounded search\s*\n.*?(?=\n\n?(?:##? |<claude-mem-context>)|\s*\Z)",
            BOUNDED_SEARCH_BLOCK,
            old,
            count=1,
        )
    elif "<claude-mem-context>" in old:
        new = old.replace("<claude-mem-context>", BOUNDED_SEARCH_BLOCK + "\n\n<claude-mem-context>", 1)
    elif old.strip():
        new = old.rstrip() + "\n\n" + BOUNDED_SEARCH_BLOCK + "\n"
    else:
        new = BOUNDED_SEARCH_BLOCK + "\n"
    if new and not new.endswith("\n"):
        new += "\n"

    if new != old:
        backup(md)
        md.write_text(new)
        print(f"+ {md}: updated Bounded search block")
    else:
        print(f"= {md} up to date")

# 8. Claude Code auto-compact window — keep at Claude Code's 400k default ("auto"),
#    resetting stale >400k (e.g. 1000000) overrides without shrinking smaller custom caps.
COMPACT_CEILING = 400_000


def parse_token_count(val):
    if isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return int(val)
    if isinstance(val, str):
        m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([kKmM]?)\s*", val)
        if m:
            mult = {"": 1, "k": 1_000, "m": 1_000_000}[m.group(2).lower()]
            return int(float(m.group(1)) * mult)
    return None


claude_profiles = [HOME / ".claude", HOME / ".claude-api"]
if os.environ.get("CLAUDE_CONFIG_DIR"):
    claude_profiles.append(Path(os.environ["CLAUDE_CONFIG_DIR"]))

seen_cfgs = set()
for prof in claude_profiles:
    cfg = prof / "settings.json"
    if not cfg.exists():
        continue
    key = str(cfg.resolve())
    if key in seen_cfgs:
        continue
    seen_cfgs.add(key)
    d = load_json(cfg)
    changed = 0
    if (parse_token_count(d.get("autoCompactWindow")) or 0) > COMPACT_CEILING:
        d["autoCompactWindow"] = "auto"
        changed += 1
    ms = d.get("modelSettings")
    if isinstance(ms, dict):
        for model_cfg in ms.values():
            if isinstance(model_cfg, dict) and (parse_token_count(model_cfg.get("autoCompactWindow")) or 0) > COMPACT_CEILING:
                model_cfg["autoCompactWindow"] = "auto"
                changed += 1
    env = d.get("env")
    if isinstance(env, dict) and (parse_token_count(env.get("CLAUDE_CODE_AUTO_COMPACT_WINDOW")) or 0) > COMPACT_CEILING:
        del env["CLAUDE_CODE_AUTO_COMPACT_WINDOW"]
        changed += 1
    if changed:
        save_json(cfg, d)
        print(f"+ {cfg}: reset {changed} autoCompactWindow override(s) >400k to 'auto'")
    else:
        print(f"= {cfg}: autoCompactWindow <=400k/auto")

print("\nDONE" if not problems else "\nPROBLEMS:\n- " + "\n- ".join(problems))
print("Restart each agent. New Codex hooks need approval in Codex (/hooks).")
sys.exit(1 if problems else 0)
