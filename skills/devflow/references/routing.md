# Routing and resuming work

Use roles as preferences, not a benchmark. Resolve actual IDs and supported
effort levels from current runtime capabilities. Respect model pins, provider
restrictions, data boundaries and spending limits. Prefer the current provider
within each row. For ties use the listed order. Deduplicate actual targets.

| Role | Preferred candidates | Effort when supported |
| --- | --- | --- |
| Strongest (uncertain diagnosis, high risk, independent review) | Opus, Neon, Astra | high |
| Planning (multi-step design or repair) | Fable, Carbon, Astra | high |
| Mid (bounded implementation) | Sonnet, Helium, Sol | medium |
| Match (test, fix, verify) | current writer, then its assigned role | inherit |

For a straightforward task keep one session. Before delegating, show the
resolved choices briefly and set the model and supported effort explicitly.
Delegate only when authorized. If this runtime cannot route, use the active
session if it satisfies the request and disclose the limitation. Do not claim
a switch or independent review that did not happen.

## Automatic failover on a model limit

1. Trigger only on a confirmed model service rate or usage limit. An app's
   HTTP 429, failing test, context overflow, missing permission or ambiguous
   timeout is not a model quota. Respect retry-after and shared quota scopes.
2. Record the phase, failed target, observed evidence, pending check and
   repair attempts used. Confirm the previous writer has stopped. Inspect
   partial edits and external effects before resuming. Never replay a push,
   deployment or other side effect whose outcome is unknown.
3. Automatically select the next available permitted target in the same row,
   including other providers when allowed. Then Mid or Planning may use
   Strongest. Strongest may use a planning candidate only if also qualified
   for the required review or diagnosis. Keep explicit pins and quality floors.
   Never switch providers if the runtime requires separate consent for that.
4. Try each distinct target once per interrupted phase. Skip known exhausted
   quota pools until reset. Carry this list across handoffs. Name the switch
   and reason briefly. Resume at the pending check with one writer. Changing
   models consumes no repair attempt and never resets counts. Count any
   completed failed repair once, even if the model then hits a limit.
5. If exhausted, checkpoint the remaining work, blocked targets, known reset
   time and smallest decision needed. Stop without a retry loop. A skill can
   direct a running orchestrator, but cannot revive a rate-limited host session.

## Advisor

A second opinion that reads and never edits: one fresh subagent with read-only
tools, at the Strongest role. Give it paths (design doc, `.claude-notes/NOTES.md`,
code, failing output) and the question, and keep your own answer out. It returns
a recommendation with evidence; the main session decides and records why. It
consumes no repair attempt. Without subagents, skip it and say so.

## Handoff and evidence

Pass scope, approved decisions, file paths and ownership, initial working
changes, reproduction, expected vs actual, attempts and disproved hypotheses,
available tool rules (rtk proxy for raw output, use `codegraph_explore` first for code navigation at any repo size with `.codegraph/`,
CLI `codegraph explore` if MCP is unavailable and `codegraph node` for a single symbol or file,
Bash output under 4 KB: Read with `offset: 1` for files, one command per call, ctx_execute only for output you cannot bound, ponytail full), and the next acceptance check. Use concise redacted excerpts.
On return include diff scope, commands, producer exit codes, before/after
results, checks skipped and remaining uncertainty. Compact at or before
`min(400k, model limit)` (400k on 1M models, matching Claude Code's default;
native ceiling on 200k models; avoid stretching to 1M) and preserve
these details plus relevant `MEMORY.md` findings through compaction. For delegated fixes the parent reruns the original
scenario, regression and an adjacent case. For high-impact work also seek a
fresh independent review when authorized. Disclose unavailable checks.
