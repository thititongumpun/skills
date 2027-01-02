"""setup_agent_tools.py run against a throwaway home, with stub commands on PATH.

Run: python3 -m unittest discover -s tests
"""
import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/sync-skill-installs/scripts/setup_agent_tools.py"


class SetupAgentTools(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / "home"
        self.bin = Path(tmp.name) / "bin"
        self.home.mkdir()
        self.bin.mkdir()
        self.rtk_config = self.home / ".config/rtk/config.toml"
        for name in ("context-mode", "codegraph", "rg", "npm"):
            self.stub(name, "")
        self.stub("rtk", f"echo 'Config: {self.rtk_config}'")

    def stub(self, name, body):
        path = self.bin / name
        path.write_text(f"#!/bin/sh\n{body}\n")
        path.chmod(0o755)

    def write(self, path, text):
        path = self.home / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def run_script(self):
        # PATH holds only the stubs, so nothing is installed or downloaded.
        result = subprocess.run(
            [sys.executable, str(SCRIPT)], text=True, capture_output=True, timeout=60,
            env={"HOME": str(self.home), "PATH": str(self.bin), "LANG": "C.UTF-8"},
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_backup_is_the_file_from_before_the_run(self):
        before = json.dumps({"autoCompactWindow": 1000000})
        settings = self.write(".claude/settings.json", before)
        self.run_script()  # writes settings.json twice: hook, then autoCompactWindow
        self.assertEqual(json.loads(settings.read_text())["autoCompactWindow"], "auto")
        self.assertEqual(settings.with_name("settings.json.bak-agent-tools").read_text(), before)

    def test_rtk_config_stays_valid_toml(self):
        for label, dirs in (
            ("one line", '[".git", "target"]'),
            ("one line, last comma", '[".git", "target",]'),
            ("many lines", '[\n    ".git",\n    "target",\n]'),
            ("many lines, no last comma", '[\n    ".git",\n    "target"\n]'),
            ("empty", "[]"),
        ):
            with self.subTest(label):
                self.write(self.rtk_config, f"[filters]\nignore_dirs = {dirs}\n\n[hooks]\nexclude_commands = ['curl']\n")
                self.run_script()
                config = tomllib.loads(self.rtk_config.read_text())
                ignored = config["filters"]["ignore_dirs"]
                self.assertIn(".codegraph", ignored)
                if label != "empty":
                    self.assertLessEqual({".git", "target"}, set(ignored))
                self.assertEqual(set(config["hooks"]["exclude_commands"]), {"curl", "rg", "grep", "cat", "head", "tail"})

    def test_text_after_an_old_bounded_search_section_is_kept(self):
        for heading in ("# My rules", "## My rules"):
            with self.subTest(heading):
                md = self.write(".claude/CLAUDE.md", f"Intro\n\n## Bounded search\n\nold text\n\n{heading}\n\nKeep me\n")
                self.run_script()
                text = md.read_text()
                self.assertNotIn("old text", text)
                self.assertIn(f"{heading}\n\nKeep me\n", text)

    def test_own_codegraph_text_survives_the_installer(self):
        block = "<!-- CODEGRAPH_START -->\n{}\n<!-- CODEGRAPH_END -->\n"
        own = [self.write(path, "Intro\n\n" + block.format("my rule") + "\n" + block.format("my second rule"))
               for path in (".claude/CLAUDE.md", ".pi/agent/AGENTS.md", ".config/opencode/AGENTS.md")]
        fresh = self.write(".codex/AGENTS.md", "Talks about `<!-- CODEGRAPH_START -->`\n")
        locked = self.write(".other/README.md", "not ours")
        locked.chmod(0)
        # like the real installer: one fresh block, whatever was there
        files = " ".join(f"'{path}'" for path in [*own, fresh])
        self.stub("codegraph", f"for f in {files}; do echo '{block.format('installer text')}' > \"$f\"; done")
        self.run_script()
        for path in own:
            with self.subTest(path):
                self.assertIn("my rule", path.read_text())
                self.assertIn("my second rule", path.read_text())
                self.assertNotIn("installer text", path.read_text())
        self.assertIn("installer text", fresh.read_text())

    def test_second_run_changes_nothing(self):
        self.write(".claude/settings.json", "{}")
        self.write(".claude/CLAUDE.md", "Intro\n")
        self.write(self.rtk_config, '[filters]\nignore_dirs = [".git"]\n')
        self.run_script()
        files = {p: p.read_text() for p in self.home.rglob("*") if p.is_file()}
        self.run_script()
        self.assertEqual(files, {p: p.read_text() for p in self.home.rglob("*") if p.is_file()})


if __name__ == "__main__":
    unittest.main()
