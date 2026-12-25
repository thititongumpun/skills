"""Every skill in skills/ is listed where agents look for it."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Listing(unittest.TestCase):
    skills = {path.parent.name for path in ROOT.glob("skills/*/SKILL.md")}

    def test_plugin_json_lists_every_skill(self):
        listed = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())["skills"]
        self.assertEqual({Path(path).name for path in listed}, self.skills)

    def test_agents_md_has_a_row_for_every_skill(self):
        rows = re.findall(r"^\| `([^`]+)` \|", (ROOT / "AGENTS.md").read_text(), re.M)
        self.assertEqual(set(rows), self.skills)


if __name__ == "__main__":
    unittest.main()
