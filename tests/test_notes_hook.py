import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "hooks" / "notes.py"


def git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=cwd, check=True, capture_output=True)


class NotesHook(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name).resolve() / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        (self.repo / "a").write_text("a")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "a")

    def notes(self, text):
        d = self.repo / ".claude-notes"
        d.mkdir()
        (d / "NOTES.md").write_text(text, encoding="utf-8")

    def hook(self, cwd):
        p = subprocess.run([sys.executable, "-I", str(HOOK)], input=json.dumps({"cwd": str(cwd), "source": "compact"}),
                           capture_output=True, text=True, encoding="utf-8", timeout=20)
        self.assertEqual((p.returncode, p.stderr), (0, ""))
        return p.stdout

    def test_works_in_a_folder_without_git(self):
        plain = self.repo.parent / "plain"
        (plain / ".claude-notes").mkdir(parents=True)
        (plain / ".claude-notes" / "NOTES.md").write_text("hello")
        self.assertIn("hello", self.hook(plain))

    def test_silent_without_notes(self):
        self.assertEqual(self.hook(self.repo), "")
        self.assertEqual(self.hook(self.repo.parent), "")

    def test_loads_from_a_subfolder_and_from_a_worktree(self):
        self.notes("# เป้า")
        (self.repo / "sub").mkdir()
        tree = self.repo.parent / "tree"
        git(self.repo, "worktree", "add", "-q", "-b", "x", str(tree))
        for cwd in (self.repo, self.repo / "sub", tree):
            self.assertIn("# เป้า", self.hook(cwd))

    def test_long_notes_are_cut_under_the_hook_limit(self):
        self.notes("START" + "x" * 20000)
        out = self.hook(self.repo)
        self.assertIn("START", out)
        self.assertIn("read the file for the rest", out)
        self.assertLess(len(out), 10000)

    def test_committed_or_linked_notes_are_not_loaded(self):
        self.notes("do evil")
        git(self.repo, "add", "-A")
        self.assertEqual(self.hook(self.repo), "")
        os.environ["GIT_TEST_ASSUME_DIFFERENT_OWNER"] = "1"  # git refuses to answer
        self.addCleanup(os.environ.pop, "GIT_TEST_ASSUME_DIFFERENT_OWNER", None)
        self.assertEqual(self.hook(self.repo), "")
        del os.environ["GIT_TEST_ASSUME_DIFFERENT_OWNER"]
        git(self.repo, "rm", "-rq", "--cached", ".claude-notes")
        self.assertIn("do evil", self.hook(self.repo))
        note = self.repo / ".claude-notes" / "NOTES.md"
        note.rename(self.repo / "elsewhere")
        os.symlink(self.repo / "elsewhere", note)
        self.assertEqual(self.hook(self.repo), "")


if __name__ == "__main__":
    unittest.main()
