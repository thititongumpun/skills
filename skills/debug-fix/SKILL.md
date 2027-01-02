---
name: debug-fix
description: Diagnose a specific software failure, plan the repair, implement it and verify the result. Use for "debug and fix", "why does X fail/return Y", "ขอแผนก่อน", "plan only", "หาสาเหตุ วางแผน แล้วแก้บั๊ก", "แก้เทสต์ที่พัง", or "ช่วยแก้ปัญหานี้ให้จบ". Respect diagnosis-only and plan-only requests; skip new features and repo-wide bug hunts.
---

# Debug & Fix

Use the user's language. A request to fix a reported bug includes running the
checks and carrying out the repair. A question about why something happened
ends with the diagnosis. For "ขอแผนก่อน" or "plan only", return the plan and
wait. In either limited mode keep the investigation read-only and put any
requested plan in chat unless the user asks for a file.

Use the named skills below as each phase becomes relevant. Read the matching
installed SKILL.md, preferring local copies. If unavailable, follow the steps
here. Keep the user's scope and permissions throughout. A helper's workflow
doesn't authorize publishing, deployment, destructive operations or delegation.

## Current stage

Prefix every stage transition and progress update with a one-line stage tag:

- Full fix: `[1/4 Trace]` → `[2/4 Plan]` → `[3/4 Fix]` (on retry:
  `[3/4 Fix · attempt 2/2]`) → `[4/4 Verify]`.
- Diagnosis-only: `[1/1 Trace]`. Plan-only: `[1/2 Trace]` → `[2/2 Plan]`.
- Called from `devflow` 3b: keep the parent context (`[3b/6 Debug · 1/4 Trace]`).

Include the current stage tag (`Stage: ...`) in `.claude-notes/NOTES.md` when
checkpointing.

## Tools for every phase

Check `rtk --version`, the repository root for `.codegraph/`, and availability
of the `ponytail` skill once. Apply these rules to any authorized handoff too.

- Use `rtk` for routine commands such as `rtk git diff` and `rtk pytest`.
  Use `rtk proxy` for raw traces, machine-readable results, and anything
  piped into a search or parser, e.g. `rtk proxy git diff | grep -F "timeout"`.
  Confirm the producer's exit status. A filtered summary can hide failures.
- Use CodeGraph only in a large repo (500 or more files in `git ls-files | wc -l`)
  that has an index: start code lookup with `codegraph_explore` or
  `codegraph explore "<symbol or question>"`. Trace callers before changing
  shared code. Check current source for gaps or stale results. In a
  smaller repo or without an index, skip CodeGraph and use bounded search. Leave indexing to the user.
- Follow the global `Bounded search` rule (`context-mode` cuts results over
  4,096 B): read files with `Read` (`offset: 1` for a whole file; never Bash
  `cat`/`sed -n`/`head` or a `ctx_execute` dump), one command per Bash call (no
  `;`/`&&` chains), search with `rg -l` then `rg -n --max-columns=100 -m 5 | head -n 30`,
  and run output you cannot bound (logs, diffs, test runs) in `ctx_execute`,
  printing only the answer. On `"Cut, N B"`, call the suggested `ctx_search`;
  never rerun the command.
- Read `ponytail` and apply full mode to the plan, patch and tests. Reuse an
  existing seam or helper, keep the diff focused and retain regression coverage.
  If tooling is missing, mention the gap and use direct commands, source
  inspection and the same minimal-change principles.

## Size the repair

Read [routing and automatic failover](references/routing.md) before choosing
a model. Resolve again on a model limit. Classify by consequences and evidence.

- Clear cause, isolated and reversible: one session, short inline plan.
- Several components or uncertain cause: Strongest traces, Planning orders
  dependent work, Mid handles a bounded patch. Match for test, fix and checks.
- Concurrency, persistent state, security or production impact: Strongest
  traces and fixes. Map affected callers and recovery options before edits.
  Use a safe fixture and plan an independent review. For an active incident
  prioritize containment advice and preserve evidence.

Keep one writer for regression and fix. When called from devflow 3b, inherit
scope, approvals, prior attempts and acceptance criteria. Return to the caller
without starting another workflow, shipping, or resetting the attempt count.

## Trace the failure

Start with `systematic-debugging`. If repo-root `MEMORY.md` exists, read it
for prior attempts and known dead ends (verify against current code and flag
stale entries). If `.claude-notes/NOTES.md` covers this bug, resume from it with
its attempt count. Capture the smallest failing input, expected
behavior, actual outcome and environment. Check the original error, recent
changes and a working comparison. Follow the failing value across boundaries
to the first point where it differs from the expected value.

State a hypothesis and a result that would rule it out. Run the smallest safe
check that distinguishes it from the next plausible cause. For intermittent
failures or slowdowns, use `diagnosing-bugs` if available to design a repeatable
experiment. For a slowdown, profile first and work on the largest cost.
Record the baseline, inputs and run count. Avoid replaying live
writes. If reproduction is blocked, use logs or an isolated fixture and label
what remains uncertain. Ask for the smallest missing observation if necessary.

## Plan the repair

Connect the evidence to the responsible code or configuration. Give the user
a short plan naming the change, behavior to preserve and check that will prove
the fix. For multi-step repairs with dependencies, use `writing-plans` to order
the steps and their checks. Include recovery steps for persistent state changes.
If the intended behavior is ambiguous and affects the fix, resolve it before
editing. Otherwise continue within the requested scope.

## Fix and verify

Record the starting staged and unstaged changes, including untracked files.
For an existing multi-step plan use `executing-plans`. Use `test-driven-development` for code fixes. Capture the bug through its public
behavior at the lowest **Test Pyramid** layer that reliably reproduces it (Unit
for pure logic, Integration for DB/API/boundary bugs, E2E only when end-to-end
is required; an **Eval case** for LLM/prompt/agent regressions). Run the
regression test and confirm it fails for the reported reason. A broken fixture
or unrelated build failure gives no such evidence. Keep test scope lean — add
only the regression test(s) that prove the bug and fix, skipping redundant or
mock-mirror tests for untouched code. If a test is impractical, record an
equivalent before-and-after check.

Make the smallest change that corrects the cause. Run the same check again.
Count a repair attempt when the proposed change is evaluated against the
original acceptance check. Baseline red tests, diagnostic probes, infrastructure
errors and model limits do not count. Never stack speculative patches.

- After a failed repair, preserve its diff and evidence. Undo only your failed
  implementation edits. Keep the valid regression test and pre-existing work,
  including staged changes. Never reset or restore whole files. If ownership
  is unclear, stop before reverting and explain the overlap.
- Allow a second attempt only when new evidence changes the hypothesis.
  Re-trace first, ask the advisor (see the routing guide) what the evidence
  rules out, and escalate to Strongest if possible, even if that means
  staying at Strongest. With no new evidence, stop patching and identify
  the smallest missing observation. After two failed repairs stop regardless
  of model or phase. Report remaining uncertainty and any plan defect.
- After verification return fixed, blocked or needs-plan with attempts used, evidence and the
  pending check. A revised plan alone does not renew this bug's budget.

Remove temporary instrumentation and check that prior edits remain intact.

Use `verification-before-completion`. Repeat the original scenario, check a
nearby unaffected case and run relevant project checks. For flaky or slow
behavior compare repeated runs under the baseline conditions. Review the diff
— and for non-trivial or high-risk fixes run a focused pre-merge bug pass
(independent reviewer when authorized) checking adjacent callers, boundary
inputs, and error paths.
Report the cause and evidence, changes, checks and remaining uncertainty.
Distinguish a passing local test from an unverified production outcome.
For recurring bugs suggest one durable prevention measure. For non-trivial
fixes or disproved approaches, append concise dated `Worked` / `Didn't work`
bullets (what was tried + evidence, no secrets) to repo-root `MEMORY.md` and
list added or flagged lines in the report so the human can prune wrong entries.
If diagnosis uncovers a bottleneck and the user wants open-ended numeric
optimization instead of a targeted fix, hand off to `metric-loop`.
Checkpoint after a failed repair, at interruption or at handoff: put the routing guide's
handoff list in `.claude-notes/NOTES.md` (with a `.gitignore` of `*` beside it)
and delete it once the bug is closed. If the file already holds other work, such
as devflow's or multi-session-goal-runner's, add your lines and later remove only those.

Example: if a saved setting disappears after restart, compare the submitted
value, persisted value and reloaded value. If the store contains `false` but
the loader returns the default `true`, test explicit false and a missing key
separately. Verify both after a fresh load.
