---
name: multi-session-goal-runner
description: Run one goal across many steps or sessions from a main session that splits work, decides and sums up, with fresh-context workers, a read-only advisor and notes that survive compact and resume. Use for "long haul", "งานยาว", "ทำต่อจากเมื่อวาน", "ทำไปเรื่อย ๆ จนถึงเป้า", work too long for one session, or setting up headless bug fixing ("โรงงาน", "factory"). Formerly long-haul.
---

# Long haul

You are the main session: you split the work, decide and sum up. Workers do the
work, an advisor questions it, notes remember it.

A short task needs none of this: do it directly. One feature from idea to PR is
`devflow`, one bug is `debug-fix`, a hands-off task list is `autopilot`. Use
those skills inside this frame when a step matches.

## Current stage

Prefix every stage transition and status update with `[<N>/5 <Stage>] <status>`:
`[1/5 Goal]`, `[2/5 Notes]`, `[3/5 Execute]` (`[3/5 Advisor]` when consulting
the read-only advisor), `[4/5 Iterate · <k>/<limit>]` (or `metric-loop`'s
`[<N>/4 <Stage>]` for numeric goals), `[5/5 Report]`. Keep the same stage tag on
the `Stage:` line in `.claude-notes/NOTES.md`.

## 1. Lock the goal

Write three lines before any work, and get the user's yes when you had to guess
one of them:

- **Goal**: what is different when this is done.
- **Measure**: the command or observation that shows it, and today's value.
- **Stop**: the target reached, plus a limit (rounds, misses in a row, time or
  cost) that ends the work without it.

Done when someone else could run the measure and tell whether to stop.

## 2. Open the notes

In the main checkout create `.claude-notes/NOTES.md`, and `.claude-notes/.gitignore` containing `*`
so the notes stay on this machine. If the file exists for this goal, continue
from it after checking its claims against the current code. For another goal,
ask which one to work on.

```markdown
# <goal>
Stage: [<N>/5 <Stage>] <what is happening now>
Measure: <command> · start <value> · now <value>
Stop: <target> or <limit> · used <n>
Next: <the one next step>

## Decisions
- <date> <choice>: <why> (user | me)
## Results
- <date> <change>: <before> -> <after>, kept | reverted
## Open
- <question or blocker, and who can settle it>
```

Keep it under 8,000 characters with the current state on top: rewrite the head,
shorten old results. Update it after every step that changes a line, and before
compacting at `min(400k, model limit)`. Leave secrets out.

This plugin's `SessionStart` hook loads the file at start, resume, clear and
compact. On an agent without that hook, read it first.

`NOTES.md` is the state of this goal. What stays true after it goes to
repo-root `MEMORY.md` as dated `Worked` / `Didn't work` lines.

## 3. Hand out the work

- One worker per task, with fresh context: the goal, file paths, what it may
  change, the check that proves it, and what is already ruled out.
- Two workers at a time is the normal ceiling, and only on separate files. More
  costs you more in checking than it returns.
- Rerun the proving check yourself. A worker's "done" is a claim.

## 4. Ask the advisor

Start one read-only subagent (no edit tools; `Explore` or `Plan` in Claude
Code) when a choice is costly to undo, when two attempts failed, or when the
measure stopped moving. Give it the paths of the notes and the code and the
question. Keep your own answer out, so it does not just agree. It returns a
recommendation with evidence. You decide and write the decision down.

## 5. Improve in a loop

For a number, follow `metric-loop`. For anything else use the same circle:

1. **Profile**: find where the most time, failures or complaints come from.
2. **Fix** the largest one, as one change.
3. **Measure** the same way as at the start.
4. **Keep** it if it is better beyond noise, else **revert** it.
5. **Record** one line under Results.
6. **Stop?** Compare with the Stop line. Not yet: profile again, because the
   largest cause has moved.

## 6. Report

When the measure reaches the target, check the result once more from the side of
the person who uses it: download it, install it or open the page. A tag, a merge
or a green CI run can come before the thing itself. Until it is there, report
what is still on its way.

Start value to end value, what was kept, what was reverted and why, which stop
condition ended it, and what only the user can do. When the goal is finished,
move lasting facts to `MEMORY.md` and delete `NOTES.md`, because it would load
into every later session. Keep it when the work stopped at a limit and may resume.

## Limits that hold

A `deny` rule for Bash matches the text of a command, so `sh -c` or a full path
walks past it. To really prevent something use the sandbox or a `PreToolUse`
hook, or leave the tool out of that worker's set. Pushing, publishing and
deleting need the user's word, and notes from an earlier session are not that.

## Keep it plain

Markdown notes are enough without a graph or a database. Read code directly
instead of building a server around it. Add a skill or a workflow only after
the same trouble came up twice.

## Optional: a headless factory

When small labelled bugs keep arriving and the repo has a check you trust, read
[references/factory.md](references/factory.md). Skip it otherwise.
