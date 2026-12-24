#!/usr/bin/env python3
"""PreToolUse hook for Read: add offset=1 to a Read that has no range.

context-mode cuts a Read result over 4,096 B unless the call has offset or limit,
and denies an unranged Read of a file over 16,384 B before this rewrite counts.
So this only touches files up to 16,384 B. Any error: no output, the Read runs unchanged.
"""
import json
import os
import stat
import sys

# Read handles these by type, not by line
SKIP = (".ipynb", ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp")

try:
    event = json.load(sys.stdin)
    args = event["tool_input"]
    path = os.path.join(event.get("cwd", ""), os.path.expanduser(args["file_path"]))
    st = os.stat(path)
    if (
        not args.keys() & {"offset", "limit", "pages"}
        and not path.lower().endswith(SKIP)
        and stat.S_ISREG(st.st_mode)
        and 0 < st.st_size <= 16384
    ):
        # no permissionDecision: the normal permission check still runs
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "updatedInput": dict(args, offset=1),
        }}))
except Exception:
    pass
