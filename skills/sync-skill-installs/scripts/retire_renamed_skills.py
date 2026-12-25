#!/usr/bin/env python3
"""Move installed copies of this repo's skills that still have their old name out of the way.

A copy goes only when the skill is installed under its new name and the old copy is ours:
the skills lock says so, or its description starts like the new one. Someone else's skill
with the same name stays. Copies are moved to ~/.agents/renamed-skills-backup, not deleted.
"""
import json
import os
import re
import shutil
import time
from pathlib import Path

RENAMED = {
    "autopilot": "plan-delegate-review-task",
    "context-diet": "trim-unused-agent-tools",
    "debezium": "debezium-cdc-advisor",
    "debug-fix": "root-cause-bug-fix",
    "devflow": "idea-to-pull-request",
    "explain-repo": "explain-unfamiliar-repo",
    "fetch-403": "read-blocked-web-page",
    "long-haul": "multi-session-goal-runner",
    "metric-loop": "optimize-one-metric",
    "n8n-upgrade": "upgrade-self-hosted-n8n",
    "peekaboo-teams": "send-teams-chat-on-mac",
    "rabbitmq": "rabbitmq-build-and-operate",
    "repo-heal": "whole-repo-bug-sweep",
    "skills-doctor": "check-skill-dependencies",
    "thai": "chat-in-thai",
    "yolo": "unattended-overnight-run",
}
HOME = Path.home()
SHARED = HOME / ".agents/skills"
LOCK = HOME / ".agents/.skill-lock.json"
BACKUP = HOME / ".agents/renamed-skills-backup" / time.strftime("%Y%m%d-%H%M%S")


def description(folder):
    try:
        front = (folder / "SKILL.md").read_text(encoding="utf-8").split("---\n")[1]
    except (OSError, IndexError, UnicodeDecodeError):
        return ""
    found = re.search(r"^description:\s*[>|]?-?(.*?)(?=^[\w-]+:|\Z)", front, re.S | re.M)
    return " ".join(found[1].split())[:50] if found else ""


def main():
    try:
        lock = json.loads(LOCK.read_text())
    except (OSError, ValueError):
        lock = {}
    locked = lock.get("skills", {})
    roots = [SHARED, Path.cwd() / ".agents/skills", HOME / ".codex/skills",
             HOME / ".gemini/skills", HOME / ".gemini/config/skills",
             *HOME.glob(".claude*/skills"), *HOME.glob(".t3/userdata/providers/antigravity/*/config/skills")]
    if os.environ.get("CLAUDE_CONFIG_DIR"):
        roots.append(Path(os.environ["CLAUDE_CONFIG_DIR"]).expanduser() / "skills")
    dropped = False
    for old, new in RENAMED.items():
        current = description(SHARED / new)
        if not current:
            continue
        ours_by_lock = locked.get(old, {}).get("source") == "thititongumpun/skills"
        for root in dict.fromkeys(roots):
            folder = root / old
            if folder.is_symlink() or not folder.is_dir():
                continue  # propagate_skills.sh prunes links left without a target
            if not (description(folder) == current or (ours_by_lock and root == SHARED)):
                print(f"KEEP {folder}: not this repo's skill")
                continue
            target = BACKUP / str(folder.relative_to(folder.anchor)).replace(os.sep, "_")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(folder), str(target))
            print(f"{old} -> {new}: moved {folder} to {target}")
        if ours_by_lock and not (SHARED / old).exists():
            del locked[old]
            dropped = True
    if dropped:
        temp = LOCK.with_suffix(".tmp")
        temp.write_text(json.dumps(lock, indent=2) + "\n")
        temp.replace(LOCK)


if __name__ == "__main__":
    main()
