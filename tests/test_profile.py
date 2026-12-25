"""scan.py and doctor.sh read the profile in use, and scan.py counts subagent calls."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1] / "skills"


class Profile(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()

    def write(self, path, data):
        path = self.home / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, separators=(",", ":")) + "\n")

    def run_in_home(self, *cmd, **env):
        return subprocess.run(
            [str(c) for c in cmd], cwd=self.home, text=True, capture_output=True, timeout=60,
            env={"HOME": str(self.home), "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", **env},
        )

    def scan(self, **env):
        result = self.run_in_home(sys.executable, SKILLS / "trim-unused-agent-tools/scripts/scan.py", "--json", **env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_scan_reads_mcp_servers_of_the_profile_in_use(self):
        self.write(".claude.json", {"mcpServers": {"default-server": {}}})
        self.write("other/.claude.json", {"mcpServers": {"other-server": {}}})
        self.assertEqual([row["name"] for row in self.scan()["mcp"]], ["default-server"])
        other = self.scan(CLAUDE_CONFIG_DIR=str(self.home / "other"))
        self.assertEqual([row["name"] for row in other["mcp"]], ["other-server"])

    def test_scan_counts_plugin_subagents_and_skills(self):
        self.write(".claude/settings.json", {"enabledPlugins": {"reviewer@market": True, "idle@market": True}})
        self.write(".claude/projects/p/s.jsonl", {"message": {"content": [
            {"type": "tool_use", "name": "Agent", "input": {
                "description": "Check it", "prompt": 'say "hi" {now}', "subagent_type": "reviewer:strict"}},
            {"type": "tool_use", "name": "Skill", "input": {"args": "x", "skill": "reviewer:check"}},
        ]}})
        calls = {row["name"]: row["calls"] for row in self.scan()["plugins"]}
        self.assertEqual(calls, {"reviewer@market": 2, "idle@market": 0})

    def test_doctor_finds_plugins_of_the_profile_in_use(self):
        self.write("other/plugins/installed_plugins.json", {"plugins": {"superpowers@market": [], "context7@market": []}})
        doctor = SKILLS / "check-skill-dependencies/scripts/doctor.sh"
        found = self.run_in_home("/bin/bash", doctor, CLAUDE_CONFIG_DIR=str(self.home / "other")).stdout
        ok = next(line for line in found.splitlines() if line.startswith("OK:"))
        self.assertIn("superpowers", ok)
        self.assertIn("context7", ok)


if __name__ == "__main__":
    unittest.main()
