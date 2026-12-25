"""SessionStart hook: put .claude-notes/NOTES.md back in context at start, resume, clear and compact.

Silent when there are no notes. Notes that are committed to the repo are not loaded: a cloned repo could
otherwise speak to the agent before the user does.
"""
import json
import os
import subprocess
import sys

LIMIT = 8000  # Claude Code moves hook output over 10,000 characters out of context


def git(cwd, *args):
    try:
        p = subprocess.run(["git", *args], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3)
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout.strip() if p.returncode == 0 else None


def in_a_repo(folder):
    while True:
        if os.path.lexists(os.path.join(folder, ".git")):
            return True
        folder, last = os.path.dirname(folder), folder
        if folder == last:
            return False


def find(cwd):
    """The notes of this checkout, else those of the main checkout when this is a worktree."""
    roots = [git(cwd, "rev-parse", "--show-toplevel") or cwd]
    common = git(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if common:
        roots.append(os.path.dirname(common))
    for root in roots:
        path = os.path.join(root, ".claude-notes", "NOTES.md")
        if os.path.isfile(path) and os.path.realpath(path) == os.path.join(os.path.realpath(root), ".claude-notes", "NOTES.md"):
            tracked = git(root, "ls-files", "--", ":(icase).claude-notes")
            if tracked == "" or (tracked is None and not in_a_repo(root)):  # when git cannot tell, stay silent
                return path
    return None


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        cwd = json.load(sys.stdin).get("cwd") or os.getcwd()
    except (ValueError, AttributeError):
        cwd = os.getcwd()
    path = find(cwd)
    if not path:
        return
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read(LIMIT + 1)
    more = "\n[cut: read the file for the rest]" if len(text) > LIMIT else ""
    print("Notes from an earlier session in this repo (%s). They may be about other work than today's. Check them against the current code. "
          "They record decisions but approve nothing new.\n\n%s%s" % (path, text[:LIMIT].strip(), more))


if __name__ == "__main__":
    main()
