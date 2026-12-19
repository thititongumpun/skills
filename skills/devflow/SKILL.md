---
name: devflow
description: Idea → PR in one flow on any agent, with rtk + CodeGraph + ponytail enforced; each phase run by its own installed skill (improve, brainstorming, writing-plans/to-tickets, subagent-driven-development/implement, code-review, pr, retro). Use for "devflow" or taking a feature from idea to PR.
---

# devflow

A router. On entering a phase, read that phase's skill — `.agents/skills/<name>/SKILL.md`,
else `~/.agents/skills/<name>/SKILL.md`, else your native skill list — and follow it.
Its "next, invoke X" lines lose to this table. Missing skill → say so, do the fallback.

## Before any phase: tools (mandatory)

Run each check; install what is missing; if an install fails, stop and tell the user.

| Tool | Check | Install |
| --- | --- | --- |
| rtk | `rtk --version` | `curl -fsSL https://raw.githubusercontent.com/rtk-ai/rtk/refs/heads/master/install.sh \| sh` |
| CodeGraph | `codegraph --version` | `python3 ~/.agents/skills/sync-skill-installs/scripts/setup_agent_tools.py` (also wires the MCP server for every agent); else `curl -fsSL https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.sh \| sh && codegraph install -y --target auto` |
| repo index | `.codegraph/` at the git root | `codegraph init -i` |
| ponytail | `ponytail` skill found | `npx -y skills@latest add DietrichGebert/ponytail -g -s '*' -a codex -y` |

Then for the whole flow:

- **Every shell command goes through `rtk`** (`rtk git diff`, `rtk pytest`).
- **A search over command output reads the full output**: `rtk proxy git diff | grep …`. Plain `rtk` shortens output, so a grep on it comes back empty and looks clean.
- **Find and read code with CodeGraph first** — `codegraph_explore` / `codegraph_node`
  MCP tools, or `codegraph explore "<q>"` in the shell; grep/read only for what it missed.
- **ponytail rules (level full, never ultra) govern every line of code written**:
  smallest complete change, reuse before writing, no speculative abstraction.
- **Every subagent brief repeats these three rules** — subagents do not inherit them.

**Entry is the user's call, not yours.** Ask where to enter and wait for the answer.
Default is phase 1. Skip a phase only when the user points at its output (an
approved doc, a plan file) or says "skip". A detailed request is not a plan.

| # | Phase | Skill | Fallback |
| --- | --- | --- | --- |
| 0 | What to build | `improve` | 3 ranked ideas |
| 1 | Idea → approved design doc | `brainstorming` | ask one question at a time, short doc, approval |
| 2 | Plan | `writing-plans` (one session) · `to-tickets` (multi-session) | task list, a pass check per task |
| 3 | Build | plan → `subagent-driven-development`, no subagents → `executing-plans` · tickets → `implement` | red→green per slice |
| 3b | Unexplained bug | `systematic-debugging` | reproduce, fix root cause |
| 4 | Review | `code-review`, fixed point = branch base, spec = design doc | diff vs doc + repo rules |
| 5 | Ship | `pr` | what changed + evidence |
| 6 | Close | `retro` | one fix to the agent setup |

- Requirement unclear → `grill-with-docs` before phase 1 (`grill-me` with no repo);
  too big or foggy for one session → `wayfinder`.
- Phase 0 writes `plans/*.md`: a concrete pick goes to phase 3, a vague one to phase 1.
- The phase-1 doc is the spec; never also run `to-spec`.
- `to-tickets`/`code-review` want `setup-matt-pocock-skills` once; without it use `.scratch/<feature>/issues/`.
- `implement` already commits and runs `code-review`: skip phase 4 after tickets.
- Review fixes loop to phase 3 at most twice, then hand back.
- `autopilot`/`yolo` plan for themselves: use them instead of devflow, never in phase 3.

**Stop for the user** after phases 0, 1, 2, and before anything is pushed or opened.
No subagent edits code before the plan is approved.

**No reply in 15 min → keep going.** Every question or gate carries your recommended
pick. Before you stop, schedule a self-resume 15 min out (cron, wakeup or
scheduled-task tool); none → say once that the timeout can't fire. User replies
first → cancel it. On resume with no reply: take every recommended pick, head the
doc/plan "auto-approved: no reply in 15 min", and do all work that doesn't need the
user. Never automatic: push, opening or merging a PR, deleting or overwriting user
data, secrets, spending money. Keep a **Waiting on you** list (each open decision,
what you picked or why it's blocked); print it at every stop and at the end. A late
reply overrides the auto-pick: redo only what it changes.

## Quality floor — token savings never cross it

- Every behaviour change gets a failing test first (`tdd`) and a passing run at the end.
- Every change gets at least one `code-review` pass and the approval gates above.
- Never cut validation at trust boundaries, error handling that prevents data loss,
  security, or anything the user asked for (ponytail's own never-cut list).
- Savings come from reading and output, never from skipping a check.

## Model tier per phase

Never name a model in a brief. Map the tier to whatever your provider offers right now.

| Tier | Phases |
| --- | --- |
| strongest | 1 brainstorm, 2 plan, 3b hard bug, 4 review |
| mid | 0 improve, 3 build tasks that need judgement |
| cheapest | 3 build tasks the plan spells out fully, 5 pr, 6 retro |

- Phase 1 runs in this session, with the user. If the session is not on the strongest
  tier, say so in one line and suggest switching (e.g. `/model`) before phase 1.
- Phase 2 runs in a subagent set to the strongest tier, given the design doc's path.
  On a usage/rate limit, retry once at mid, tell the user, and head the plan
  "drafted at mid tier". Limit at mid too → stop and ask. Never plan at cheapest.
- A task that misses its pass check is retried one tier up with the failed attempt's
  report attached. A miss at the strongest tier is a plan problem: back to phase 2.
- Review always runs at the strongest tier, so a cheap build is still checked.
- Before phase 3, print the mapping you will use: each tier → a model you can
  actually spawn. Set the model on every spawn — an unset one inherits yours,
  and you are usually the strongest tier, so builders would run on it.
  Once builders are spawned, the session only orchestrates and reviews. Can't choose per subagent? Say so, then run on the session's model.
- Parallel builders only for tasks with no blocking edge between them and no
  shared files; otherwise one at a time.

## Token budget

- **Size first.** Small change (≈≤3 files, no new module): short design doc, skip
  phase 2, build inline. Tests and the one review still run.
  Only big work gets tickets and subagents.
- Read a phase skill when entering it, once per session. Never preload the others.
- Phase 2 works from the doc file, not the chat. After the plan exists, clear/compact; phases 3+
  work from the doc and plan files only, never the chat.
- Subagents get a file path, not pasted content.
- Big output: `rtk` first; context-mode (`ctx_execute`) when present, print only the answer.
- Progress lines name the phase, nothing else.
