# Headless factory

`scripts/factory.py` takes GitHub issues one at a time: triage, one attempt at a
fix, then a draft PR for a person or a hand-off with the reason.

```
python3 <skill folder>/scripts/factory.py --repo . run 12 15 --check "npm test" --setup "npm ci"
python3 <skill folder>/scripts/factory.py --repo . status
```

## Before the first run

1. Needs `claude`, `gh`, and `bwrap` with `socat` on Linux (`sudo apt-get install
   bubblewrap socat`) or macOS. Native Windows has no sandbox: use WSL2.
2. The check must pass on the main branch without network and leave only files
   that git ignores. The factory stops when it does not.
3. The label is a name this script chose, not one GitHub has. Make it once per repo:
   `gh label create factory --description "The factory may try this issue"` (or
   use one you have with `--label <name>`).
4. The user reads an issue and adds the label. It is the permission: an issue is text from outside, and anyone may write one.
5. Run one issue without `--pr` and read the branch with the user. Add `--pr`
   when they say so.

## What holds it

| Risk | What stops it |
| --- | --- |
| Runs forever or costs too much | `--timeout` per step, `--budget` per model call |
| Reads keys, sends data out | sandbox without network; common key folders, agent logins, the repo's `.env*` and tokens in the environment are hidden. Other files on the machine stay readable, so read the diff before `--pr` on a public repo |
| Harms your branches | the repo's `.git` is read-only for the model |
| Pushes or merges | the model has no such tool; the script pushes one branch and opens a draft |
| Changes CI, agent rules or git settings | the change is handed to a person instead |
| Says it works when it does not | the script runs the check itself, before the change and again on a clean copy with only the patch |

The sandbox lowers the risk and is no proof against a determined attacker, so a
person reads every PR. `--setup` runs with network, before the model starts.

## Reading the result

`status` prints the dashboard, also kept in `.claude-notes/factory.md`:

- **review**: draft PR open. Check the cause and that the test fails without the fix.
- **ready**: branch made, not pushed. The row shows the command that publishes it.
- **handoff**: a person is needed. The reason says where to start, and an attempt that was made is kept as `.claude-notes/issue-<n>.patch`. `root-cause-bug-fix` can take it from there.
- **error**: setup, sign-in, the check or publishing. Fix that, then run again, or publish by hand when the row says the branch is made.
- **skipped**: closed, no label, or the branch exists. Delete the branch to start over.

Count `review` PRs that were merged unchanged. If most need rework, tighten
which issues get the label before running more.
