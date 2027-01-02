---
name: metric-loop
description: Iterative numeric-goal optimization loop — lock metric, guardrails, and budget, measure baseline with noise floor, test one hypothesis per iteration on an isolated branch, commit only verified gains, log to MEMORY.md, and compact at 400k. Use for "metric loop", optimizing latency/runtime/bundle/score/throughput, "ลองตอนกลางคืน", or "autoresearch".
---

# Metric Loop

Iterative optimization when the goal is a measurable number (latency, test
runtime, bundle size, eval score, accuracy, throughput, memory) rather than a
fixed feature list. Works on any agent — use a fresh subagent per trial when
available, or run inline and compact between batches.

When invoked via `yolo` (unattended/overnight), keep `yolo` Overrides 1 (one
up-front question burst, then silent), 3 (skip & log unsafe actions), 4
(morning handback), 5 (task trail), and 6 (`Build lazy` + untrusted content).
When invoked directly, via `devflow`, or via `autopilot`, report one compact
status line after each iteration and stop if a blocking decision appears.

## Current stage

Prefix every stage transition and iteration update with `[<N>/4 <Stage>]` and
keep the same stage line at the top of the run trail:

- `[1/4 Contract]` — locking metric, guardrails, scope, budget, branch
- `[2/4 Baseline]` — verifying guardrails, measuring baseline + noise floor
- `[3/4 Iterate · <k>/<max>]` — one compact status line per trial
  (`<hypothesis> · <before> -> <after> · kept|reverted`)
- `[4/4 Handback]` — final review brief and next actions

## 1. Lock the contract up front

Resolve all five before editing — infer what you can from the repo and ask only
what is genuinely missing:

1. **Primary metric & command**: exact single number to optimize, direction
   (`lower` or `higher`), and the exact runnable command that prints it.
2. **Guardrails**: exact correctness command(s) (tests, typecheck, lint — plus
   an eval suite / quality floor when optimizing LLM, prompt, agent, or
   retrieval pipelines) that must stay green on every kept change, plus any hard
   constraints.
3. **Editable scope**: files/directories allowed to change, and what is
   off-limits (especially benchmark/eval harnesses and test assertions).
4. **Stop budget**: max iterations (default `12`), consecutive-no-improvement
   cap (default `4`), plus optional target threshold or wall-clock cap.
5. **Branch**: isolated working branch (default `opt/<slug>-<YYYYMMDD>`, or
   `yolo/opt-<slug>-<YYYYMMDD>` under `yolo`). Never work on `main` and never
   push without explicit approval.

## 2. Baseline before any edit

1. Start from a clean working tree on the isolated branch. If overlapping
   uncommitted edits exist, stop and report instead of clobbering them.
2. Run the guardrail command(s) and confirm they pass at baseline.
3. Run the measurement command clean. If the metric is timing- or
   variance-sensitive, run it 3 times and record median and spread as the
   **noise floor**.
4. If `.claude-notes/NOTES.md` covers this run, resume from it with its remaining
   budget. Read repo-root `MEMORY.md` (if present); verify entries against current code
   and flag stale or wrong ones. Record the contract, baseline, and noise floor
   in the run trail (`.claude/autopilot-tasks.md` under `autopilot`/`yolo`, else
   `.claude-notes/NOTES.md`, with a `.gitignore` of `*` beside it).

## 3. Iterate: try, measure, keep or revert

Repeat until a stop condition fires:

1. **Read `MEMORY.md`**: check `Worked` and `Didn't work` so failed ideas are
   never retried.
2. **Profile**: measure where the metric is spent (profiler, bundle report,
   per-test times, failing eval cases) at the start and again after every kept
   change. Record the largest contributor.
3. **One hypothesis**: pick one focused, reversible change to that contributor. Apply `ponytail` / `Build lazy` — smallest diff, no speculative
   rewrites, no new dependencies unless justified by the metric.
4. **Isolated trial**: if subagents are available, run the single hypothesis in
   a fresh subagent (isolated context) with `rtk`, bounded search, and
   untrusted-content/secrets rules included in the brief. Without subagents,
   apply the edit directly in the current session.
5. **Guardrails first**: run the correctness command(s). Any failure reverts
   immediately — never measure a broken build.
6. **Measure identically**: run the exact same measurement command (and same
   repeat count for noisy metrics). Preserve raw command output (`rtk proxy`
   when parsing numbers).
7. **Keep or revert**:
   - **Keep** only when guardrails pass AND the metric strictly beats
     best-so-far beyond the noise floor: commit only the iteration's touched
     files with `<metric>: <before> -> <after>` in the commit message, update
     best-so-far, reset consecutive misses to `0`, and append a dated one-liner
     under `Worked` in `MEMORY.md` (what was tried + measured delta, no secrets).
   - **Revert** on regression, tie, gain within noise, or guardrail failure:
     restore only the iteration's touched files (`git checkout -- <files>`) and
     remove untracked files created by that trial — never `git reset --hard`
     over unrelated work. Increment consecutive misses and append a dated
     one-liner under `Didn't work` in `MEMORY.md` (idea, measured value, why).
8. **Checkpoint & compact**: append one row to the run trail. Compact
   orchestrator context at or before **`min(400k, model limit)`** (400k on 1M
   models; before the native auto-compact ceiling on 200k models), retaining
   only branch, contract, baseline, best score, remaining budget, and
   `MEMORY.md` path.

## 4. Anti-cheat and early-stop rules

- **Never game the metric**: do not weaken tests, skip cases, hardcode/cache
  fixture answers, or edit the benchmark script unless explicitly in scope.
- **Stop early** when: target threshold is reached, consecutive misses hit the
  cap, max iterations/time is reached, or 2 consecutive runs fail due to
  environment/infra errors (report under `Still broken:` instead of burning
  turns).
- **Never push, merge to `main`, or touch live/external state** without
  explicit user authorization.

## 5. Review handback

Before handing back a multi-commit or non-trivial branch, run one focused
pre-merge bug pass over the cumulative diff (`git diff <base>...HEAD`, using an
independent reviewer if available) to catch edge-case, stale-cache, or
concurrency bugs that passed the guardrails, and include any confirmed findings.

Present a compact review brief (or `yolo` Override 4's four headings when
running unattended):

- **Results**: branch name, baseline → final best (absolute and % delta), and
  one line per kept commit (`<sha> <change>: <before> -> <after>`).
- **Dead ends / issues**: top reverted ideas (one line each) and any infra
  blocker (`Still broken:` if stopped early).
- **Assumptions**: noise-floor or scope judgment calls.
- **Next actions (user)**:
  - `You: review commits on <branch> and merge or discard — nothing was pushed.`
  - `You: review and prune new Worked / Didn't work entries in MEMORY.md so wrong AI memories don't stick.`
- **Notes**: once nothing is left to resume, delete this run's part of `.claude-notes/NOTES.md`.
- Final count line: `<N> iterations, <K> kept, <R> reverted, <baseline> -> <best>`.
