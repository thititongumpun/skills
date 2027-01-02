---
name: repo-heal
description: Use when the user asks to find bugs across a whole repo, review or audit the entire codebase, find refactor or simplification opportunities repo-wide, or says "repo heal", "repo health", "full sweep", "review everything", /repo-heal. Works on any repo, single-package or monorepo.
---

# Repo Heal

One pass over any repo: cheap models review each module in parallel, an expensive model reviews the merged result, then you fix what the user picks. Built from existing skills; this file sets the order, the model routing, the gates, and the missing-skill check.

## Step 0: Skill preflight (always first)

Check every row below. A skill is missing only if it is in neither place:
1. the session's available-skills list, or
2. `claude plugin list` (plugin installed) or `~/.claude/skills/<name>/` (personal skill).

A skill can be installed but absent from the list: plugins with `disable-model-invocation: true` (e.g. `i-have-adhd`) are hidden from the model and the Skill tool refuses them. Installed-but-hidden = present: read its `SKILL.md` from `~/.claude/plugins/cache/<marketplace>/<plugin>/<version>/skills/<name>/` and follow it instead of invoking it. Never report it as missing.

| Skill | Needed for | Install source |
|---|---|---|
| `ponytail:ponytail-audit` | bugs, security, load, risky untested code, delete/merge/split | `claude plugin marketplace add DietrichGebert/ponytail` then `claude plugin install ponytail@ponytail` |
| `mattpocock-skills:codebase-design` | deep-module / seam / refactor opportunities | `claude plugin marketplace add mattpocock/skills` then `claude plugin install mattpocock-skills@mattpocock` |
| `simplify` | clean the fix diff | built into Claude Code: `claude update` |
| `code-review` | bug check of the fix diff | built into Claude Code: `claude update` |
| `security-review` (optional) | security pass | built into Claude Code: `claude update` |
| `superpowers:systematic-debugging`, `superpowers:test-driven-development`, `superpowers:verification-before-completion` (optional) | fixing bugs | `claude plugin install superpowers@claude-plugins-official` |
| `mattpocock-skills:domain-modeling` (optional) | ADR + glossary in Step 6 | same plugin as `codebase-design` |
| `i-have-adhd:i-have-adhd` | progress report format | `claude plugin marketplace add ayghri/i-have-adhd` then `claude plugin install i-have-adhd@i-have-adhd` |

If anything is missing:
1. Tell the user which skills are missing, what each was for, and the exact install command.
2. Ask with AskUserQuestion: **Install now** / **Continue without them** / **Stop**.
3. Install only on an explicit yes. After a plugin install, tell the user it loads after `/reload-plugins` or a session restart, and stop until it is loaded.
4. On "continue without": do that step by hand and label it "(manual, skill missing)" in the report.

Never install silently. Never skip the check because the step "can be done by hand".

## Progress reports (every step, every run)

Load `i-have-adhd:i-have-adhd` once after the preflight (invoke it, or read its `SKILL.md` if it is installed but hidden); its rules hold for the whole run. Use the stage tag `[<N>/6 <Stage>]` — `[0/6 Preflight]`, `[1/6 Split modules]`, `[2/6 Module review]`, `[3/6 Final review]`, `[4/6 Report & ask]`, `[5/6 Fix]`, `[6/6 Lock it in]`. Announce `[<N>/6 <Stage>] <action>` when entering a step, and after each step finishes (and whenever a subagent returns), send a progress report in this exact shape:

```
[N/6 <Stage>] done: <what now exists, concrete>
Next: [N+1/6 <Next stage>] <the one action happening now>
Remaining:
1. <step> ~<time>
2. <step> ~<time>
Total left: ~<time>
```

Times are concrete minutes, scaled to the module map from Step 1 (e.g. "~3 min: 4 sonnet agents in parallel"). Re-estimate each report; say so when an estimate grew and why. Skill missing and user chose "continue without": use the same shape anyway.

## Step 1: Split into modules

Find the module boundaries the repo already declares, first match wins:
1. Workspace config: `go.work`, `pnpm-workspace.yaml` / `package.json` `workspaces`, `Cargo.toml` `[workspace]`, `pyproject` / `uv` workspace, moon/nx/turbo projects.
2. Conventional dirs: `apps/*`, `packages/*`, `services/*`, `libs/*`, `cmd/*` + `internal/*`.
3. Single package: top-level dirs under `src/` (or the package root), grouping tiny dirs together.

Read the root README / CLAUDE.md / AGENTS.md / MEMORY.md (if present; flag stale memory entries) and each module's own one. Use `codegraph_explore` if `.codegraph/` exists. Note each module's language, size (files/LOC), test command, and whether it touches auth, money, secrets, user input, or data writes ("risky").

## Step 2: Module review on cheap models (parallel, read-only)

Dispatch one subagent per module, all in one message so they run concurrently. Pick the tier per module:

| Module | Model |
|---|---|
| Config, docs, scripts, small (< ~2k LOC), UI-only | `haiku` |
| Normal app/library code | `sonnet` |
| Risky (auth, money, secrets, concurrency, data writes, migrations) | `sonnet`, never `haiku` |

Each subagent brief contains: module path, language, test command, "read-only, change nothing", and this task: invoke `ponytail:ponytail-audit` and `mattpocock-skills:codebase-design` scoped to the module (plus `security-review` if risky); verify every bug by reading the code path or running a repro/test; return ALL findings, no top-N cap, as `file:line | severity | what breaks | evidence | fix size S/M/L`, unconfirmed ones marked "unconfirmed". Cross-module concerns go in a separate "seams" list.

No Agent tool in this runtime: review modules one by one yourself.

## Step 3: Final review on an expensive model

Hand the merged module findings, the seams lists, and the module map to one final reviewer. Its job: drop false positives (re-check each bug against the code), catch cross-module bugs and duplicated logic the per-module passes could not see, re-rank everything.

Pick the chain by how hard the merged result is. **Complex** if any is true, else **Simple**:
- 2+ risky modules, or any high-severity bug in a risky module
- the seams lists hold real cross-module concerns
- more than 5 modules, or more than ~30k LOC reviewed

The user naming a reviewer, or asking to keep it cheap, overrides this (cheap → Simple).

| Complex chain | Simple chain |
|---|---|
| 1. Fable | 1. Opus |
| 2. Gemini 4 Argon | 2. Gemini 4 Neon |
| 3. Opus | 3. Sonnet |
| 4. Gemini 4 Neon | |
| 5. Sonnet | |

How to call each:
- Fable / Opus / Sonnet: Agent with `model: "fable"` / `"opus"` / `"sonnet"`.
- Gemini 4 Argon / Neon: `delegate_task` with provider `antigravity`, model `gemini-4-argon` / `gemini-4-neon` (T3 Code only; call `orchestrator_capabilities` once first). Not available → skip it.

Use the first in the chain that works. Move to the next one when a call fails with rate limit, quota, overloaded, usage limit, or "model unavailable", or when the model is not offered. Say in the report which reviewer ran and which ones were skipped and why. Do not retry the same exhausted model in a loop.

## Step 4: Report and ask

One ranked list, most severe first. Each item: `file:line`, what breaks in plain words, evidence (repro/test/trace), fix size (S/M/L). Group: **Bugs** → **Security** → **Cross-module** → **Refactor/design** → **Delete/simplify**. Header line: modules reviewed, model per module, Simple/Complex and why, final reviewer.

**Every confirmed finding is reported, no cap.** Module reviewers and the final reviewer return all findings, never a "top N".

- Write the full ranked list to `repo-heal-report.md` (scratchpad dir if the runtime has one, else the repo root, untracked), each item numbered (B1, S1, X1, R1, D1 by group).
- In chat: the header, then per group the count and the top items (the i-have-adhd 5-per-group display cap applies here only), then "+N more in <absolute path to report>". Never present the shown items as the whole result.

Then ask which items to fix, by number, from the full list (e.g. "B1-B7, S2" or "all bugs"). Do not change code before the user picks.

## Step 5: Fix (only the picked items)

- Bug: `superpowers:systematic-debugging` (root cause) → failing test first (`superpowers:test-driven-development`) at the lowest **Test Pyramid** layer that reproduces it (Unit/Integration/E2E, or an **Eval case** for AI/LLM logic) → fix. Keep test scope lean: test the bug and contract, skip mock-mirror or boilerplate tests.
- Refactor: use the `codebase-design` vocabulary; keep behavior identical, tests green before and after.
- Independent fixes in different modules can go to `sonnet` subagents in parallel; fixes in risky modules or across seams stay with you.
- After all fixes: invoke `simplify` on the diff, then `code-review` (adversarial pre-merge bug hunt + bloat check) and loop confirmed fixes back until clean (cap 2 rounds).
- Finish with `superpowers:verification-before-completion`: run each touched module's test command (from the project's docs, task runner, `package.json` scripts, `Makefile`, `go test ./...`, `pytest`, `cargo test`) and show the output.

## Step 6: Lock it in (so future agents keep the standard)

Fixes alone decay: the next agent brings the same patterns back. Record only what this run's fixes established, nothing generic. Strongest form first:

1. **Tool-enforced:** a rule a tool can check (unhandled errors, unused code, import boundaries, formatting) goes into the repo's existing linter / formatter / type-checker config or CI. Use the tools the repo already has; adding a new tool or changing CI needs the user's yes. Run the rule first: if it flags existing code outside this run's fixes, scope it to the fixed modules and tell the user the count.
2. **Written conventions:** a rule that needs judgment ("money logic lives only in `billing/`", "all DB writes go through `store`") goes as one short line in the repo's agent file: `CLAUDE.md` / `AGENTS.md` (the module's own if the rule is local, the root one if repo-wide). Create the file only if none exists. No duplicates of what the file already says.
3. **Decisions:** a refactor that moved a seam or renamed a concept gets an ADR and `GLOSSARY.md` entries via `mattpocock-skills:domain-modeling` (missing → preflight rules apply).
4. **Guards:** every fixed bug keeps its regression test from Step 5; name it after the bug so nobody deletes it as noise.
5. **Project memory:** record non-trivial `Worked` / `Didn't work` findings (with evidence, no secrets) in repo-root `MEMORY.md` and flag any stale entries so the user can prune wrong AI memories.

Show the user the exact lines/config changes before writing them, then apply, then rerun lint and tests. Nothing came out of the fixes worth a rule → say so and skip.

## Common mistakes

| Mistake | Instead |
|---|---|
| Starting before the preflight | Step 0 first, every run |
| Calling a skill missing because it is not in the skills list | Check `claude plugin list` too; hidden ≠ missing |
| Installing a missing plugin without asking | AskUserQuestion, install only on yes |
| One big agent over the whole repo | One cheap agent per module, then one expensive reviewer |
| `haiku` on auth/money/concurrency code | Risky modules get `sonnet` at minimum |
| Skipping the final review to save cost | Per-module passes miss cross-module bugs; walk the reviewer chain down instead |
| Fable/Argon on a small, low-risk result | Simple chain starts at Opus |
| Retrying an out-of-quota model | Fall to the next model in the chain |
| Silent stretch between steps, or "some time left" | Progress report after every step, times in minutes |
| Fixing while auditing | Steps 1-4 are read-only |
| Showing only the top 5 as the result | Full list in `repo-heal-report.md`; chat shows top per group + "+N more" |
| Reporting pattern-matched "bugs" | Each bug needs a trace, test, or repro |
| Ending at the fix, nothing recorded | Step 6: lint/CI rule, CLAUDE.md/AGENTS.md line, ADR, regression test |
| Dumping a generic style guide into CLAUDE.md | Only rules this run's fixes established |
