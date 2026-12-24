#!/usr/bin/env python3
"""Self-check for read-range.py. Run: python3 hooks/test_read_range.py"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HOOK = Path(__file__).with_name("read-range.py")


def hook(tool_input, cwd="/"):
    r = subprocess.run([sys.executable, "-I", str(HOOK)], text=True, capture_output=True,
                       input=json.dumps({"tool_name": "Read", "cwd": cwd, "tool_input": tool_input}))
    assert r.returncode == 0 and not r.stderr, r
    return json.loads(r.stdout)["hookSpecificOutput"]["updatedInput"] if r.stdout else None


with tempfile.TemporaryDirectory() as td:
    d = Path(td)
    for name, size in (("a.py", 10_000), ("edge.txt", 16_384), ("big.txt", 16_385), ("empty.txt", 0),
                       ("pic.PNG", 10_000), ("nb.ipynb", 10_000)):
        (d / name).write_bytes(b"x" * size)
    os.symlink(d / "a.py", d / "link.py")
    os.mkfifo(d / "fifo")
    p = lambda n: str(d / n)

    assert hook({"file_path": p("a.py")}) == {"file_path": p("a.py"), "offset": 1}
    assert hook({"file_path": p("edge.txt")})["offset"] == 1
    assert hook({"file_path": p("link.py")})["offset"] == 1  # Read follows symlinks too
    assert hook({"file_path": "a.py"}, cwd=td)["file_path"] == "a.py"  # input kept as given
    for untouched in ({"file_path": p("big.txt")}, {"file_path": p("empty.txt")},
                      {"file_path": p("pic.PNG")}, {"file_path": p("nb.ipynb")},
                      {"file_path": p("missing")}, {"file_path": td}, {"file_path": p("fifo")},
                      {"file_path": p("a.py"), "limit": 50}, {"file_path": p("a.py"), "offset": 3},
                      {"file_path": p("a.py"), "pages": "1"}, {}):
        assert hook(untouched) is None, untouched
    # garbage stdin: silent exit 0
    r = subprocess.run([sys.executable, "-I", str(HOOK)], text=True, capture_output=True, input="not json")
    assert (r.returncode, r.stdout, r.stderr) == (0, "", ""), r
print("OK")
