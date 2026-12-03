#!/usr/bin/env python3
"""Usage scan for context-diet: how often each plugin, standalone skill and
user MCP server was called in Claude Code transcripts, and when it was last used.

Usage: python3 scan.py [--days 90] [--json]
Prints one table per kind. In the status column, unused = no calls in the window, low = 1-2 calls.
"""
import json, os, re, sys, time
from pathlib import Path

HOME = Path.home()
DAYS = int(sys.argv[sys.argv.index("--days") + 1]) if "--days" in sys.argv else 90
AS_JSON = "--json" in sys.argv
CUTOFF = time.time() - DAYS * 86400

CALL = re.compile(r'"name":"(?:Skill|Agent|Task)","input":\{"[a-z_]+":"([^"]+)"')
SLASH = re.compile(r'<command-name>/?([A-Za-z0-9:_-]+)')
MCP = re.compile(r'"name":"mcp__([A-Za-z0-9_-]+?)__')


def load(p, default):
    try:
        return json.loads(Path(p).read_text())
    except Exception:
        return default


# name -> [count, last_ts]
hits = {}
def hit(key, ts):
    c = hits.setdefault(key, [0, 0])
    c[0] += 1
    c[1] = max(c[1], ts)

for f in (HOME / ".claude/projects").rglob("*.jsonl"):
    ts = f.stat().st_mtime
    if ts < CUTOFF:
        continue
    try:
        text = f.read_text(errors="ignore")
    except OSError:
        continue
    for m in CALL.finditer(text):
        hit("call:" + m.group(1), ts)
    for m in SLASH.finditer(text):
        hit("call:" + m.group(1), ts)
    for m in MCP.finditer(text):
        hit("mcp:" + m.group(1), ts)


def usage(pred):
    n, last = 0, 0
    for k, (c, t) in hits.items():
        if pred(k):
            n += c
            last = max(last, t)
    return n, last


def status(n):
    return "unused" if n == 0 else "low" if n <= 2 else "used"


def fmt_last(t):
    return time.strftime("%Y-%m-%d", time.localtime(t)) if t else "-"


settings = load(HOME / ".claude/settings.json", {})
rows = {"plugins": [], "skills": [], "mcp": [], "styles": []}

# Plugins: Skill/Agent/slash calls prefixed "<plugin>:" plus MCP servers named plugin_<plugin>_*
cache = HOME / ".claude/plugins/cache"
for full, on in settings.get("enabledPlugins", {}).items():
    if not on:
        continue
    name, _, market = full.partition("@")
    n, last = usage(lambda k: k.startswith(f"call:{name}:") or k == f"call:{name}"
                    or k.startswith(f"mcp:plugin_{name}_"))
    # A plugin with hooks does work without being called, so flag it as passive.
    passive = (any(cache.glob(f"{market}/{name}/*/hooks/hooks.json"))
               or name in json.dumps(settings.get("statusLine", {})))
    rows["plugins"].append({"name": full, "calls": n, "last": fmt_last(last),
                            "status": "passive" if passive and n == 0 else status(n)})

# Standalone skills in ~/.claude/skills
for d in sorted((HOME / ".claude/skills").iterdir()):
    if not (d / "SKILL.md").exists():
        continue
    n, last = usage(lambda k: k == f"call:{d.name}")
    rows["skills"].append({"name": d.name, "calls": n, "last": fmt_last(last),
                           "status": status(n), "link": d.is_symlink()})

# User-scope MCP servers from ~/.claude.json
for name in load(HOME / ".claude.json", {}).get("mcpServers", {}):
    key = re.sub(r"[^A-Za-z0-9_-]", "_", name)
    n, last = usage(lambda k: k == f"mcp:{key}")
    rows["mcp"].append({"name": name, "calls": n, "last": fmt_last(last), "status": status(n)})

# Response-style sources (Pass 2): on/off plus how much each one gets called.
plugins_on = {k.split("@")[0] for k, v in settings.get("enabledPlugins", {}).items() if v}
hooks_txt = json.dumps(settings.get("hooks", {}))
for name, on in [
    ("i-have-adhd", "i-have-adhd" in plugins_on),
    ("ponytail", "ponytail" in plugins_on),
    ("andrej-karpathy-skills", "andrej-karpathy-skills" in plugins_on),
    ("caveman hooks", hooks_txt.count("caveman-proxy") > 0),
    (f"outputStyle={settings.get('outputStyle', '-')}", "outputStyle" in settings),
]:
    base = name.split()[0].split("=")[0]
    n, last = usage(lambda k: k.startswith(f"call:{base}"))
    rows["styles"].append({"name": name, "calls": n, "last": fmt_last(last),
                           "status": "on" if on else "off"})

if "--disabled" in sys.argv:
    # Everything context-diet (or the user) turned off, with its description and
    # the command that brings it back. Used to find a capability that seems missing.
    def desc_of(md):
        m = re.search(r"^description:[ \t]*(?:[>|]-?[ \t]*\n)?\s*(.+)$", md.read_text(errors="ignore"), re.M) if md.exists() else None
        return m.group(1).strip()[:200] if m else ""
    out = []
    for full, on in settings.get("enabledPlugins", {}).items():
        if on:
            continue
        name, _, market = full.partition("@")
        mf = sorted(cache.glob(f"{market}/{name}/*/.claude-plugin/plugin.json"))
        out.append({"kind": "plugin", "name": full, "desc": load(mf[-1], {}).get("description", "") if mf else "",
                    "restore": f"claude plugin enable {full}"})
    parked = HOME / ".claude/skills-disabled"
    for d in sorted(parked.iterdir()) if parked.exists() else []:
        out.append({"kind": "skill", "name": d.name, "desc": desc_of(d / "SKILL.md"),
                    "restore": f"mv ~/.claude/skills-disabled/{d.name} ~/.claude/skills/"})
    saved = HOME / ".claude/mcp-removed"
    for f in sorted(saved.glob("*.json")) if saved.exists() else []:
        out.append({"kind": "mcp", "name": f.stem, "desc": json.dumps(load(f, {}))[:200],
                    "restore": f"claude mcp add-json -s user {f.stem} \"$(cat ~/.claude/mcp-removed/{f.name})\" && rm ~/.claude/mcp-removed/{f.name}"})
    if AS_JSON:
        print(json.dumps(out, indent=1, ensure_ascii=False))
    else:
        for r in out:
            print(f"{r['kind']:<6} {r['name']:<45} {r['desc'][:90]}\n       restore: {r['restore']}")
    sys.exit(0)

rank = {"on": 0, "off": 1, "unused": 0, "low": 1, "passive": 2, "used": 3}
for v in rows.values():
    v.sort(key=lambda r: (rank[r["status"]], r["calls"], r["name"]))

if AS_JSON:
    print(json.dumps({"days": DAYS, **rows}, indent=1))
else:
    print(f"window: last {DAYS} days")
    for kind, v in rows.items():
        print(f"\n## {kind} ({len(v)})")
        for r in v:
            print(f"  {r['status']:<8} {r['calls']:>5}  last {r['last']:<10}  {r['name']}")
