"""Scripts of sync-skill-installs, run against a throwaway home."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/sync-skill-installs/scripts"


def skill(folder, description):
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(f"---\nname: {folder.name}\ndescription: {description}\n---\n\nbody\n")


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.env = {**os.environ, "HOME": str(self.home)}
        for name in ("CLAUDE_CONFIG_DIR", "CLAUDE_PROJECT_DIR", "CODEGRAPH_MIN_FILES", "CODEX_HOME", "XDG_CONFIG_HOME"):
            self.env.pop(name, None)


class RetireRenamed(Base):
    def retire(self):
        return subprocess.run([sys.executable, SCRIPTS / "retire_renamed_skills.py"], env=self.env, cwd=self.home,
                              text=True, capture_output=True, check=True).stdout

    def test_moves_our_old_copy_and_its_lock_entry(self):
        shared = self.home / ".agents/skills"
        skill(shared / "long-haul", "old words")
        skill(shared / "multi-session-goal-runner", "new words")
        lock = self.home / ".agents/.skill-lock.json"
        lock.write_text(json.dumps({"skills": {"long-haul": {"source": "thititongumpun/skills"}, "x": {"source": "o/r"}}}))
        self.retire()
        self.assertFalse((shared / "long-haul").exists())
        self.assertEqual(len(list(self.home.glob(".agents/renamed-skills-backup/*/*long-haul/SKILL.md"))), 1)
        self.assertEqual(set(json.loads(lock.read_text())["skills"]), {"x"})

    def test_moves_a_copy_without_a_lock_entry_when_the_description_matches(self):
        skill(self.home / ".agents/skills/multi-session-goal-runner", "Switch the chat to Thai. Formerly long-haul.")
        skill(self.home / ".claude/skills/long-haul", "Switch the chat to Thai.")
        skill(self.home / ".agents/skills/long-haul", "Switch the chat to Thai.")
        # the first 50 characters decide, so pad both the same way
        for path in self.home.glob(".*/skills/*/SKILL.md"):
            path.write_text(path.read_text().replace("Switch the chat", "Switch the whole running conversation in this chat"))
        self.retire()
        self.assertFalse((self.home / ".claude/skills/long-haul").exists())
        self.assertFalse((self.home / ".agents/skills/long-haul").exists())

    def test_keeps_someone_elses_skill_with_the_same_name(self):
        skill(self.home / ".agents/skills/multi-session-goal-runner", "ours")
        skill(self.home / ".agents/skills/long-haul", "theirs")
        self.assertIn("KEEP", self.retire())
        self.assertTrue((self.home / ".agents/skills/long-haul").exists())

    def test_keeps_the_old_copy_until_the_new_name_is_installed(self):
        skill(self.home / ".agents/skills/long-haul", "ours")
        self.retire()
        self.assertTrue((self.home / ".agents/skills/long-haul").exists())

    def test_new_names_exist_in_this_repo(self):
        sys.path.insert(0, str(SCRIPTS))
        self.addCleanup(sys.path.remove, str(SCRIPTS))
        from retire_renamed_skills import RENAMED
        for old, new in RENAMED.items():
            self.assertTrue((ROOT / "skills" / new / "SKILL.md").exists(), new)
            self.assertFalse((ROOT / "skills" / old).exists(), old)


class Propagate(Base):
    def test_a_parked_skill_stays_off_in_that_profile_only(self):
        for name in ("parked", "wanted"):
            skill(self.home / ".agents/skills" / name, name)
        for folder in (".claude/skills-disabled", ".claude-api", ".qwen"):
            (self.home / folder).mkdir(parents=True)
        (self.home / ".claude/skills-disabled/parked").symlink_to(self.home / ".agents/skills/parked")
        subprocess.run(["sh", SCRIPTS / "propagate_skills.sh"], env=self.env, cwd=self.home, check=True, capture_output=True)
        linked = {p: {s.name for s in (self.home / p / "skills").iterdir()} for p in (".claude", ".claude-api", ".qwen")}
        both = {"parked", "wanted"}
        self.assertEqual(linked, {".claude": {"wanted"}, ".claude-api": both, ".qwen": both})


class UpdatePacks(Base):
    def test_a_server_that_never_answers_cannot_hang_git(self):
        stubs = self.home / "bin"
        stubs.mkdir()
        for name in ("git", "claude"):
            (stubs / name).write_text("#!/bin/sh\nexit 1\n")
        (stubs / "npx").write_text('#!/bin/sh\necho "limit=$GIT_HTTP_LOW_SPEED_LIMIT time=$GIT_HTTP_LOW_SPEED_TIME"\n')
        for stub in stubs.iterdir():
            stub.chmod(0o755)
        out = subprocess.run(["sh", SCRIPTS / "update_packs.sh"], text=True, capture_output=True,
                             env={**self.env, "PATH": f"{stubs}:{self.env['PATH']}"}).stdout
        self.assertIn("limit=1000 time=60", out)
        self.assertNotIn("limit= ", out)


class Autoinit(Base):
    def start(self, files, **extra):
        (self.home / "bin").mkdir()
        stub = self.home / "bin/codegraph"
        stub.write_text(f"#!/bin/sh\necho \"$@\" > '{self.home}/called'\n")
        stub.chmod(0o755)
        repo = self.home / "repo"
        repo.mkdir()
        for i in range(files):
            (repo / f"{i}.txt").touch()
        subprocess.run(["git", "init", "-q", repo], check=True)
        subprocess.run(["git", "-C", repo, "add", "."], check=True)
        env = {**self.env, "PATH": f"{self.home}/bin:{self.env['PATH']}", **extra}
        out = subprocess.run(["sh", SCRIPTS / "codegraph-autoinit.sh"], env=env, cwd=repo, input="{}",
                             text=True, capture_output=True, check=True).stdout
        if out:
            deadline = time.time() + 5
            while not (self.home / "called").exists() and time.time() < deadline:
                time.sleep(0.05)
        return (self.home / "called").exists()

    def test_small_repo_is_not_indexed(self):
        self.assertFalse(self.start(499))

    def test_large_repo_is_indexed(self):
        self.assertTrue(self.start(500))

    def test_the_limit_can_be_changed(self):
        self.assertTrue(self.start(3, CODEGRAPH_MIN_FILES="3"))


class UsageReport(Base):
    def test_one_report_per_profile(self):
        (self.home / ".claude").mkdir()
        (self.home / ".claude-api").mkdir()
        self.env["CLAUDE_CONFIG_DIR"] = str(self.home / ".claude-api")
        out = subprocess.run(["sh", SCRIPTS / "usage_report.sh"], env=self.env, text=True,
                             capture_output=True, check=True).stdout
        self.assertNotIn("PROBLEM", out)
        reports = sorted(p.name for p in (self.home / ".cache/skill-usage").iterdir())
        self.assertEqual(reports, ["claude-api.json", "claude-api.md", "claude.json", "claude.md"])

    def test_a_tool_schema_is_not_a_call(self):
        folder = self.home / ".claude/projects/p"
        folder.mkdir(parents=True)
        (folder / "s.jsonl").write_text(
            '{"name":"mcp__a__x","description":"schema"}\n{"type":"tool_use","name":"mcp__b__y","input":{}}\n')
        (self.home / ".claude.json").write_text(json.dumps({"mcpServers": {"a": {"command": "a"}, "b": {"command": "b"}}}))
        subprocess.run(["sh", SCRIPTS / "usage_report.sh"], env=self.env, check=True, capture_output=True)
        rows = json.loads((self.home / ".cache/skill-usage/claude.json").read_text())["mcp"]
        self.assertEqual({r["name"]: r["calls"] for r in rows}, {"a": 0, "b": 1})


if __name__ == "__main__":
    unittest.main()
