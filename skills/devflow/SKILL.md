---
name: devflow
description: Idea → PR feature flow on any agent, routing each phase to its skill (improve, brainstorming, writing-plans/to-tickets, subagent-driven-development/implement, verification-before-completion, code-review, pr, retro). Use for "devflow" or taking a feature from idea to PR; standalone bugs go to debug-fix and numeric optimization goes to metric-loop.
---

# devflow

A router. On entering a phase, read that phase's skill — `.agents/skills/<name>/SKILL.md`,
else `~/.agents/skills/<name>/SKILL.md`, else your native skill list — and follow it.
Its "next, invoke X" lines lose to this table. Missing skill → say so, do the fallback.

## Entry and tools

Honor a specified starting phase. Otherwise start from the earliest missing
deliverable. Use an approved plan for build, an approved design for planning,
phase 1 for a new idea, or phase 0 when asked to suggest ideas. Ask only if the intended scope or approval is
unclear. Route a standalone bug directly to `debug-fix` and stop at its
requested outcome. Route an open-ended numeric optimization goal (latency,
test runtime, bundle size, eval score, throughput) to `metric-loop` (or `yolo`
when unattended overnight). Route a goal that spans several features
to `multi-session-goal-runner`. A detailed feature request is not plan approval.

Before phase 1 or 2, write down the goal, the check that shows it and the point
where work stops. They become the acceptance criteria.

Check tools once and include the rules in each authorized handoff.

- Use `rtk` for routine commands. Use `rtk proxy` for raw traces, parsers
  and searches over output. Preserve the producer exit status separately.
- When the repo root contains `.codegraph/`, use `codegraph_explore` first
  for code navigation at any repo size. If MCP is unavailable, run
  `codegraph explore`. Use `codegraph node <symbol-or-file>` in the terminal
  for a single symbol or file. Map affected callers and tests before edits.
  Elsewhere use bounded search. Leave indexing to the user.
- Follow the global `Bounded search` rule (`context-mode` cuts results over
  4,096 B): read files with `Read` (`offset: 1` for a whole file; never Bash
  `cat`/`sed -n`/`head` or a `ctx_execute` dump), one command per Bash call (no
  `;`/`&&` chains), search with `rg -l` then `rg -n --max-columns=100 -m 5 | head -n 30`,
  and run output you cannot bound (logs, diffs, test runs) in `ctx_execute`,
  printing only the answer. On `"Cut, N B"`, call the suggested `ctx_search`;
  never rerun the command.
- Apply `ponytail` full to plans, tests and code. Reuse existing helpers and
  keep changes focused. If a tool is missing, report it and use ordinary
  commands, direct inspection and the same quality rules. No auto-installs.
- If `MEMORY.md` exists at repo root, read it before planning or building so
  failed approaches aren't repeated. Verify entries against current code and
  flag stale or wrong ones for the user to prune.

## Phases

**Current stage:** start every phase transition and progress update with a
one-line stage tag: `[<phase>/6 <Stage>] <one-line status>` — `[0/6 Improve]`
(when phase 0 runs), `[1/6 Design]`, `[2/6 Plan]`, `[3/6 Build]`
(`[3b/6 Debug]`, `[3c/6 Verify]`), `[4/6 Review]`, `[5/6 Ship]`, `[6/6 Close]`.
Keep the `/6` total when starting mid-flow or skipping a phase, and note any
skip in one clause (e.g. `[3/6 Build] Skipped 2/6 Plan (small change) — ...`).
Mirror the active stage in any native task/progress list if available.

| # | Phase | Skill | Fallback |
| --- | --- | --- | --- |
| 0 | What to build | `improve` | 3 ranked ideas |
| 1 | Idea → approved design doc | `brainstorming` | ask one question at a time, short doc, approval |
| 2 | Plan | `writing-plans` (one session) · `to-tickets` (multi-session) | task list, a pass check per task |
| 3 | Build | plan → `subagent-driven-development`, no subagents → `executing-plans` · tickets → `implement` | red→green per slice |
| 3b | Unexpected failure | `debug-fix` | systematic debugging with the same limits below |
| 3c | Verify | `verification-before-completion` | rerun acceptance checks, regression, adjacent case and relevant suite |
| 4 | Review | `code-review`, fixed point = branch base, spec = design doc | diff vs doc + repo rules |
| 5 | Ship | `pr` | what changed + evidence |
| 6 | Close | `retro` | one fix to the agent setup |

- Requirement unclear → `grill-with-docs` before phase 1 (`grill-me` with no repo);
  too big or foggy for one session → `wayfinder`.
- Phase 0 writes `plans/*.md`: an approved implementation plan goes to phase 3, a vague one to phase 1.
- For non-trivial changes (new module, architecture/schema/API change, or >3 files), run an independent read-only architecture review (Strongest / advisor) on the phase 1 design doc to catch edge cases, failure modes, coupling, and over-engineering; iterate until clean (cap 2 rounds) before locking the design. Skip for small low-risk changes.
- Every phase 2 task states an explicit **Requirement** (behavior + in/out-of-scope boundaries), a falsifiable **Definition of Done** (exact runnable check), and its **test scope** (what to test and what to skip).
- Use the approved design or supplied acceptance criteria as the spec.
- `to-tickets`/`code-review` want `setup-matt-pocock-skills` once; without it use `.scratch/<feature>/issues/`.
- Reuse a ticket review only if it covers the final verified diff. Respect the user’s commit and publication scope.
- Phase 4 `code-review` includes an adversarial pre-merge bug hunt on the final diff (boundary conditions, error/state/concurrency paths, silent regressions, and bloated low-value tests — confirmed by trace or repro) before phase 5 Ship; confirmed fixes loop to phase 3 at most twice, then hand back.
- `autopilot`/`yolo` plan for themselves: use them instead of devflow, never in phase 3 (both also support `metric-loop` for numeric optimization).
- Before closing (phase 6 or final handback), append concise dated one-line
  `Worked` / `Didn't work` bullets (what was tried + evidence, no secrets) to
  repo-root `MEMORY.md` for non-trivial findings or dead ends, and list added
  or flagged lines in the handback so the human can delete anything wrong.

## Checkpoints and recovery

Respect explicit phase approvals and the user's authorized scope. Confirm
design and plan before delegated edits unless already approved. Pause at
unresolved decisions. Silence never grants approval. Require authorization
for external actions, including publishing. At a pause, at each
phase boundary, approval and failed repair, record the current stage tag
(`Stage: [<phase>/6 <Stage>]`), last verified step,
decisions, remaining attempts and next check in `.claude-notes/NOTES.md` of the
main checkout, also when you work in a worktree (with a `.gitignore` of `*`
beside it). The plugin's `SessionStart` hook loads it back; elsewhere read it
first. Resume there. When the feature closes delete it, unless it holds a
`multi-session-goal-runner` goal or other work: then remove only your own lines.

Ask the advisor (see the routing guide) before approving a design or plan that
is costly to undo, and when review fixes return to phase 3 a second time.

For high-risk work (concurrency, sensitive data, state changes or production),
map failure impact and recovery before build. Use Strongest even for small diffs.

3b owns one budget of two repairs per bug across builders, reviews and
replanning. Pass previous failed repairs to `debug-fix`. A planned red test
is not a bug. If the skill is missing, reproduce, trace the cause, test first,
then fix. Preserve existing edits and the valid test. Revert only attributable
failed changes. Stop if ownership is unclear. A second repair requires new
evidence and a revised hypothesis. Escalate to Strongest if available.

- Fixed: resume the interrupted acceptance check and complete 3c before
  review. The parent independently reruns delegated fixes.
- Needs-plan: return evidence to phase 2 for a corrected plan. Keep the
  budget. No automatic further repair after two misses.
- Blocked or no new evidence: stop patching and report the missing observation.
  A review loop never grants extra attempts for the same bug.

## Quality floor — token savings never cross it

- Every behaviour change gets a failing test first (`tdd`) and a passing run at the end, placed at the lowest **Test Pyramid** layer that catches the failure: **Unit** for pure logic/edge cases, **Integration** for DB/API/queue/contract seams, **E2E** only for critical user journeys; add **Eval testing** (fixed cases + measurable threshold/rubric) when changing prompts, LLM/agent logic, retrieval, or scoring.
- **Prevent test bloat**: test business rules, trust boundaries, contracts, and regressions; skip tests for trivial pass-throughs, framework/SDK boilerplate, static styling/copy, and mock-mirror assertions that only prove the mock ran.
- Every change gets at least one `code-review` pass (with pre-merge bug hunt) and the approval gates above.
- Never cut validation at trust boundaries, error handling that prevents data loss,
  security, or anything the user asked for (ponytail's own never-cut list).
- Savings come from reading and output, never from skipping a check.

## Model routing

Read [routing and automatic failover](references/routing.md) before selecting
models and follow it on limits. Use Mid for bounded building and routine
phases 0, 5 and 6. Use Strongest for design, uncertain diagnosis, high-risk
changes and review. Use Planning for phase 2. Keep a single writer for tests
and implementation. Prefer an independent high-impact reviewer when authorized.
For complex work split only independent tasks with disjoint file ownership:
fresh context for each, normally two at a time.
Carry approved constraints and verification evidence across handoffs.

## Token budget

- **Size first.** Small low-risk change (up to three files, no new module): short design doc, skip
  phase 2, build inline. Tests and the one review still run.
  Only big work gets tickets and subagents.
- Read a phase skill when entering it, once per session. Never preload the others.
- Phase 2 works from the doc file, not the chat. Compact at or before
  `min(400k, model limit)` (400k on 1M models, matching Claude Code's default;
  before the native auto-compact ceiling on 200k models — compact at phase
  boundaries rather than stretching to 1M). On compaction retain user
  decisions, file paths, evidence, outstanding checks, remaining attempts and
  `MEMORY.md` deltas.
- Subagents get a file path, not pasted content.
- Big output: `rtk` first; keep each Bash call under 4 KB (`rg -l`, `-m 5`, `head -n 30`, one command per call); run logs, diffs or broad searches in `ctx_execute` and print only the answer, never a file dump.
- Report material findings, switches and blockers briefly.

## Example

Triggers: *"run devflow to add coupon codes from idea to PR"*, *"start devflow at phase 3 using plans/coupons.md"*.

```markdown
[2/6 Plan] Task 1 — Cart.apply_coupon()
- Requirement: apply fixed or percent discount in `cart.py`; do not touch checkout UI.
- Definition of Done: `pytest tests/test_cart.py` fails before, passes after.
- Test scope: unit tests for valid, expired, and >100% bounds; skip getter boilerplate.
```

Checkpoint in `.claude-notes/NOTES.md`:

```markdown
Stage: [3c/6 Verify] Task 1 green, 3b repairs used: 0/2
Decisions: fixed-amount discount floors at 0 (approved by user)
Next: [4/6 Review] code-review against branch base
```
