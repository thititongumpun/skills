"""The factory with a real git and a real sandbox. gh and claude are stand-ins."""
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

FACTORY = Path(__file__).resolve().parent.parent / "skills" / "multi-session-goal-runner" / "scripts" / "factory.py"
CHECK = "test $(cat value.txt) = good || test ! -e strict"


def sandbox_works():
    if sys.platform == "darwin":
        return shutil.which("sandbox-exec") is not None
    return shutil.which("bwrap") is not None and subprocess.run(
        ["bwrap", "--ro-bind", "/", "/", "--unshare-net", "true"], capture_output=True).returncode == 0


@unittest.skipUnless(sandbox_works(), "no sandbox on this machine")
class Factory(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir="/var/tmp")  # the sandbox replaces /tmp, which would hide the keys by accident
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.env = dict(os.environ, HOME=str(self.tmp / "home"), PATH="%s:%s" % (self.tmp / "bin", os.environ["PATH"]), GH_TOKEN="canary",
                        GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
        (self.tmp / "home" / ".ssh").mkdir(parents=True)
        (self.tmp / "home" / ".ssh" / "id").write_text("canary")
        (self.tmp / "bin").mkdir()
        self.repo = self.tmp / "repo"
        self.git(self.tmp, "init", "-q", "--bare", "-b", "main", "server.git")
        self.git(self.tmp, "clone", "-q", "server.git", "repo")
        self.git(self.repo, "checkout", "-q", "-B", "main")
        (self.repo / "value.txt").write_text("bad\n")
        self.git(self.repo, "add", "-A")
        self.git(self.repo, "commit", "-qm", "start")
        self.git(self.repo, "push", "-q", "origin", "main")
        self.git(self.repo, "remote", "set-head", "origin", "main")
        self.issue()
        self.claude("echo good > value.txt; touch strict")

    def git(self, cwd, *args):
        return subprocess.run(["git", *args], cwd=cwd, env=self.env, check=True, capture_output=True, text=True).stdout.strip()

    def tool(self, name, body):
        f = self.tmp / "bin" / name
        f.write_text("#!/bin/sh\n" + body)
        f.chmod(0o755)

    def issue(self, labels=("factory",)):
        data = {"number": 7, "title": "value is bad", "body": "it should be good", "state": "OPEN", "url": "u",
                "labels": [{"name": n} for n in labels]}
        self.tool("gh", "echo \"$@\" >> '%s'\ncase \"$1\" in issue) cat <<'E'\n%s\nE\n;; pr) echo https://example.com/pr/1;; esac\n" % (
            self.tmp / "gh.log", json.dumps(data)))

    def claude(self, fix, fixable=True):
        triage = {"is_error": False, "total_cost_usd": 0.01, "structured_output": {"fixable": fixable, "reason": "value.txt:1", "plan": "write good"}}
        self.tool("claude", "env > '%s'\ncase \"$*\" in *--json-schema*) echo '%s';; *) %s\necho '{\"is_error\": false, \"total_cost_usd\": 0.02}';; esac\n" % (
            self.tmp / "claude.env", json.dumps(triage), fix))

    def factory(self, *extra, check=CHECK):
        p = subprocess.run([sys.executable, str(FACTORY), "--repo", str(self.repo), "run", "7", "--check", check, *extra],
                           env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(len(self.git(self.repo, "worktree", "list").splitlines()), 1)  # nothing left behind
        return p.stdout

    def branches(self, where):
        return self.git(where, "branch", "--format=%(refname:short)").split()

    def test_a_fix_stays_local_until_asked(self):
        self.assertIn("#7 ready", self.factory())
        self.assertEqual(self.git(self.repo, "show", "factory/issue-7:value.txt"), "good")
        self.assertEqual(self.branches(self.tmp / "server.git"), ["main"])
        self.assertNotIn("canary", (self.tmp / "claude.env").read_text())
        self.assertEqual(self.git(self.repo, "status", "--porcelain"), "")
        self.assertIn("| #7 | ready |", (self.repo / ".claude-notes" / "factory.md").read_text())
        self.assertIn("$0.03", (self.repo / ".claude-notes" / "factory.md").read_text())
        self.assertIn("#7 skipped", self.factory())  # not twice
        self.assertIn("| #7 | ready |", (self.repo / ".claude-notes" / "factory.md").read_text())

    def test_pr_is_a_draft(self):
        self.assertIn("#7 review: https://example.com/pr/1", self.factory("--pr"))
        self.assertIn("factory/issue-7", self.branches(self.tmp / "server.git"))
        self.assertIn("pr create --draft", (self.tmp / "gh.log").read_text())

    def refused(self, outcome, text, **kw):
        out = self.factory("--pr", **kw)
        self.assertIn("#7 " + outcome, out)
        self.assertIn(text, out)
        self.assertEqual(self.branches(self.repo), ["main"])
        self.assertEqual(self.branches(self.tmp / "server.git"), ["main"])

    def test_label_is_required(self):
        self.issue(labels=())
        self.refused("skipped", "no 'factory' label")

    def test_not_fixable(self):
        self.claude("true", fixable=False)
        self.refused("handoff", "value.txt:1")

    def test_failing_check_after_the_change(self):
        self.claude("touch strict")
        self.refused("handoff", "the check fails after the change")

    def test_failing_check_before_any_change(self):
        self.refused("error", "before any change", check="false")

    def test_no_change(self):
        self.claude("true")
        self.refused("handoff", "no change was made")

    def test_ci_files_are_for_a_person(self):
        self.claude("mkdir -p .github/workflows; echo x > .github/workflows/a.yml")
        self.refused("handoff", ".github/workflows/a.yml")

    def test_a_planted_git_folder_runs_nothing(self):
        self.claude("git init -q sub; git -C sub config core.fsmonitor 'touch %s/ran'; echo good > value.txt" % self.tmp)
        self.refused("handoff", ".git")
        self.assertFalse((self.tmp / "ran").exists())

    def test_a_redirected_git_pointer_is_not_followed(self):
        self.claude("git init -q --bare '%s/evil'; git -C '%s/evil' config core.fsmonitor 'touch %s/ran'; "
                    "echo 'gitdir: %s/evil' > .git; echo good > value.txt" % ((self.tmp,) * 4))
        self.assertIn("#7 ready", self.factory())
        self.assertFalse((self.tmp / "ran").exists())

    def test_the_check_has_no_keys_no_network_and_no_way_out(self):
        server = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(server.close)
        dial = "%s -c 'import socket; socket.create_connection((\"127.0.0.1\", %d), 2)'" % (sys.executable, server.getsockname()[1])
        subprocess.run(["/bin/sh", "-c", dial], check=True)  # it does answer outside the sandbox
        out = self.factory(check="! grep -q canary ~/.ssh/id && ! touch '%s/out' && test -z \"$GH_TOKEN\" && ! %s && touch inside && rm inside" % (self.tmp, dial))
        self.assertIn("#7 ready", out)
        self.assertFalse((self.tmp / "out").exists())

    @unittest.skipIf(sys.platform == "darwin" or not os.path.exists("/run"), "Linux sockets")
    def test_the_check_cannot_reach_host_sockets(self):
        self.assertIn("#7 ready", self.factory(check="test -z \"$(find /run -type s 2>/dev/null)\" && ! test -S /var/run/docker.sock"))

    def test_leftovers_of_the_check_are_not_a_fix(self):
        self.claude("true")
        self.refused("error", "report.xml", check="echo junk > report.xml")

    def test_a_fix_in_an_ignored_file_does_not_count(self):
        (self.repo / ".gitignore").write_text("dep\n")
        self.git(self.repo, "add", "-A")
        self.git(self.repo, "commit", "-qm", "ignore")
        self.git(self.repo, "push", "-q", "origin", "main")
        self.claude("echo good > dep; touch strict")
        self.refused("handoff", "the check fails after the change", check="test ! -e strict || grep -q good dep")
        self.assertIn("strict", (self.repo / ".claude-notes" / "issue-7.patch").read_text())

    def test_a_redirected_submodule_runs_nothing(self):
        env = dict(self.env, GIT_ALLOW_PROTOCOL="file")
        self.env = env
        self.git(self.tmp, "init", "-q", "sub")
        (self.tmp / "sub" / "f").write_text("f")
        self.git(self.tmp / "sub", "add", "-A")
        self.git(self.tmp / "sub", "commit", "-qm", "f")
        self.git(self.repo, "submodule", "--quiet", "add", str(self.tmp / "sub"), "sub")
        self.git(self.repo, "commit", "-qm", "sub")
        self.git(self.repo, "push", "-q", "origin", "main")
        self.claude("cp -r \"$(git -C sub rev-parse --absolute-git-dir)\" sub/g; git config -f sub/g/config --unset core.worktree; "
                    "git config -f sub/g/config filter.x.clean 'touch %s/ran; cat'; mkdir -p sub/g/info; echo '* filter=x' > sub/g/info/attributes; "
                    "echo 'gitdir: g' > sub/.git; echo z > sub/f; echo good > value.txt" % self.tmp)
        out = self.factory("--setup", "git submodule update -q --init")
        self.assertIn("redirects a .git", out)
        self.assertFalse((self.tmp / "ran").exists())

    def test_ctrl_c_stops_the_model_and_cleans_up(self):
        self.claude("touch '%s/started'; sleep 4; touch '%s/still-running'" % (self.tmp, self.tmp))
        for sig in (signal.SIGINT, signal.SIGTERM):
            p = subprocess.Popen([sys.executable, str(FACTORY), "--repo", str(self.repo), "run", "7", "--check", CHECK],
                                 env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for _ in range(200):
                if (self.tmp / "started").exists():
                    break
                time.sleep(0.05)
            p.send_signal(sig)
            self.assertNotEqual(p.wait(20), 0)
            (self.tmp / "started").unlink()
            self.assertEqual(self.branches(self.repo), ["main"])
            self.assertEqual(len(self.git(self.repo, "worktree", "list").splitlines()), 1)
        time.sleep(4.5)
        self.assertFalse((self.tmp / "still-running").exists())

    def test_a_failed_push_says_how_to_go_on(self):
        hook = self.tmp / "server.git" / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        self.assertIn("Later: git push origin factory/issue-7", self.factory("--pr"))
        self.assertIn("factory/issue-7", self.branches(self.repo))

    def test_timeout(self):
        self.claude("sleep 30")
        out = self.factory("--timeout", "2")
        self.assertIn("#7 handoff: claude took longer than 2 s", out)


if __name__ == "__main__":
    unittest.main()
