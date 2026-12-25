# skills

Personal agent skills. Plain markdown, so any coding agent can use them —
Claude Code loads them natively, everyone else reads them via `AGENTS.md`.

## Install

Copy the skill files with [skills.sh](https://skills.sh) (the `skills` CLI package — not a shell script):

```bash
npx skills@latest add thititongumpun/skills
```

Or install as a native Claude Code plugin (updates when this repo changes):

```
/plugin marketplace add thititongumpun/skills
/plugin install skills@thititongumpun
```

### Check your setup

Which skills actually work on this machine, and what's missing:

```bash
bash .agents/skills/check-skill-dependencies/scripts/doctor.sh
```

Or in Claude Code: `/check-skill-dependencies` — the same check plus the harness tools
(subagents, `AskUserQuestion`, `Artifact`) that a shell can't see. It reports
per skill, so you get "<skill> is dead" rather than "officecli missing",
and prints the exact install command for each gap. `--fix` offers to run the
safe ones. It never installs anything on its own.

Installed as a plugin, a `SessionStart` hook runs `doctor.sh --skills` on
every startup/resume: silent when the third-party skills this repo routes to
(archify, ppt-master, superpowers) are present, an error naming each missing
one and its install line when not.

### Large repos only: codegraph

In a repo of 500 or more tracked files, `explain-unfamiliar-repo`, `root-cause-bug-fix`
and `idea-to-pull-request` look code up in a [CodeGraph](https://www.npmjs.com/package/@colbymchenry/codegraph)
index rather than with grep. Smaller repos use plain search:

```bash
npm install -g @colbymchenry/codegraph
codegraph init -i        # once per large repo
```

`explain-unfamiliar-repo` offers to run `init` itself when a large repo has no
`.codegraph/`. Without codegraph at all it still works — it falls back
to reading entrypoints and config, and says in the report that the map is
shallower.

### Needed for upgrade-self-hosted-n8n: docker, curl; jq for the workflow diff

`upgrade-self-hosted-n8n` drives `docker compose` and the n8n REST API directly, so it is
dead without `docker` and `curl`. `jq` is optional — without it the
before/after active-workflow diff is printed as raw JSON for you to compare
by eye, and the skill says so.

### Needed for my-facebook-reels-workflows: ssh to the homelab

Everything runs as `ssh <alias> "cd <compose dir> && docker compose exec …"`,
so the only local dependency is an ssh alias that reaches the homelab host;
`docker` and the n8n CLI live there.

### Optional: context7

Several skills query [context7](https://context7.com) for exact library API
surfaces (client configs, Terraform provider arguments, Mermaid syntax) and
tell you to pin the doc version to what your project depends on. Without it
they fall back to fetching doc pages, which works but is slower and 403s more:

```
/plugin install context7@claude-plugins-official
```

Keyless works out of the box, rate-limited; add an Upstash API key for more.

### Codex and other agents

There is no plugin equivalent outside Claude Code, but `npx skills add` drops
the files in the vendor-neutral `.agents/skills/` layout. Point your agent at
them from your project's `AGENTS.md` — copy the table from
[AGENTS.md](AGENTS.md) in this repo, e.g.:

```markdown
## Skills
Read the matching file in full before acting on its topic:
- `.agents/skills/confluent-kafka-developer/SKILL.md` — Kafka/Confluent design, review, diagrams
```

Caveats: discovery is manual (the agent loads a skill because `AGENTS.md` says
to, not by matching descriptions), and both `/plugin install` lines above are
Claude Code syntax — elsewhere you'd wire up the context7 MCP server yourself.
**Claude Code only**: `plan-delegate-review-task` and `unattended-overnight-run` (they need subagents and a todo
tool).

## Skills

Renamed in 0.10.0. The old names still work as words in a request, not as slash commands:

| Old | New |
| --- | --- |
| autopilot | plan-delegate-review-task |
| context-diet | trim-unused-agent-tools |
| debezium | debezium-cdc-advisor |
| debug-fix | root-cause-bug-fix |
| devflow | idea-to-pull-request |
| explain-repo | explain-unfamiliar-repo |
| fetch-403 | read-blocked-web-page |
| long-haul | multi-session-goal-runner |
| metric-loop | optimize-one-metric |
| n8n-upgrade | upgrade-self-hosted-n8n |
| peekaboo-teams | send-teams-chat-on-mac |
| rabbitmq | rabbitmq-build-and-operate |
| repo-heal | whole-repo-bug-sweep |
| skills-doctor | check-skill-dependencies |
| thai | chat-in-thai |
| yolo | unattended-overnight-run |

- **root-cause-bug-fix** — reproduce a bug, trace its cause, write a regression test and
  verify the fix. A second repair requires new evidence.
- **idea-to-pull-request** — take an idea through design, planning, build, verification and
  review to an authorized PR. Unexpected failures use root-cause-bug-fix and share its
  two-attempt budget. Both skills can switch eligible models on quota limits
  when the host supports routing. Keep their bundled copies of
  `references/routing.md` identical so either skill can be installed alone.
- **optimize-one-metric** — iterative numeric-goal optimization loop for any agent
  (daytime watched or overnight via `unattended-overnight-run`): lock metric, guardrails, and
  budget, measure baseline + noise floor, try one hypothesis per iteration on
  an isolated branch, commit only verified gains beyond noise, revert misses,
  record Worked/Didn't work in `MEMORY.md` for human pruning, and compact at
  `min(400k, model limit)`.
- **multi-session-goal-runner** — one goal across many sessions: lock goal, measure and stop,
  hand tasks to fresh workers (two at a time), ask a read-only advisor, and keep
  the state in `.claude-notes/NOTES.md`, which a `SessionStart` hook loads at
  start, resume, clear and compact. Optional: `scripts/factory.py` tries labelled
  GitHub issues in a sandbox and opens draft PRs (Linux, macOS, WSL2).
  The idea comes from 9arm's diagrams in
  [สรุป State of AI ในปี 2026](https://youtu.be/1WrD07nuYOY) (Thai).
- **plan-delegate-review-task** — plans a task, runs it through subagents, reviews the
  result, loops fixes until clean (also routes numeric goals to `optimize-one-metric`).
  Claude Code only.
- **unattended-overnight-run** — unattended task execution or overnight numeric-goal optimization
  loop (via `optimize-one-metric`): asks up front, then plan → execute or iterate
  hypotheses keeping only verified gains on an isolated branch → summarize
  fully silent, logs Worked/Didn't work to `MEMORY.md`, compacts at
  `min(400k, model limit)`, and skips & logs unsafe actions for morning review.
  Claude Code only.
- **whole-repo-bug-sweep** — whole-repo bug/refactor sweep: cheap per-module reviews in
  parallel, one expensive final review, you pick what gets fixed.
- **trim-unused-agent-tools** — scans which plugins, skills and MCP servers you actually
  call, lists them with last-used dates, you tick what to turn off and which
  response styles to keep; backups + undo commands. Claude Code only.
- **confluent-kafka-admin** — Kafka/Confluent *cluster* work: provisioning,
  RBAC/ACLs, networking, scaling, DR, cost.
- **confluent-kafka-developer** — Kafka/Confluent *application* work:
  producers/consumers, Streams, Connect, ksqlDB, Flink.
- **debezium-cdc-advisor** — research a Debezium / Confluent CDC question against the
  official docs for the exact database and Debezium series, and return a ranked
  recommendation with citations; compares Debezium with Confluent-native Oracle
  CDC / XStream and builds upgrade lists from release notes.
- **read-blocked-web-page** — recover a page the fetcher was refused, without quietly
  falling back to memory.

- **chat-in-thai** — `/chat-in-thai` or "ไทย" switches the rest of the session to short, casual Thai
  (ponytail + i-have-adhd + rtk); "ไทย off" goes back to English.
- **send-teams-chat-on-mac** — send / find / open a Microsoft Teams chat on macOS via
  the Peekaboo CLI: search the chat, screenshot-verify header and draft, send,
  restore the clipboard. macOS only.

- **upgrade-self-hosted-n8n** — upgrade a self-hosted docker-compose n8n stack (n8n plus
  the `n8nio/runners` sidecar) to a pinned or latest stable tag: reads the
  official release notes and BREAKING-CHANGES for the version range, reports
  every env var or node that is deprecated, removed, or default-flipped with a
  replacement and stops for approval, unpublishes active workflows and waits
  for running executions to drain (queued ones resume on startup), snapshots DB + data volume + workflow
  and credential exports, bumps both tags together, re-publishes the paused
  workflows, then proves they are active, carried-over Wait executions
  survived, a smoke run succeeds, and 10 minutes of real executions are clean. Rollback is
  restore-from-snapshot, written out as steps, because n8n migrations don't
  revert.
- **my-facebook-reels-workflows** — sync and deploy the Thai-news → Facebook
  Reels n8n workflows (khaosod, thaipbs, sanook) between the homelab n8n
  container and the repo's `workflows/` dir: pull the live JSON, back it up,
  import an edited copy over ssh + docker compose, re-publish, restart, and
  prove every workflow is still active with a smoke run. Rollback is
  re-importing the backup.
- **explain-unfamiliar-repo** — "what does this repo even do?" Reads a codebase you didn't
  write and hands back a plain-language summary, one diagram, every external
  service it talks to that isn't in the tree, and an explicit list of what it
  couldn't work out — rather than a confident guess. Read-only. Wants
  codegraph (see above) and draws its diagram with **archify** ([tt-a1i](https://github.com/tt-a1i/archify),
  MIT) if that skill is installed; falls back to a mermaid fence if it isn't.
- **check-skill-dependencies** — what's missing on this machine and which skill each gap
  kills. Reports and prints commands; never installs on its own.
- **sync-skill-installs** — reinstalls this repo's skills into the global and
  project copies, refreshes the lock hashes, and proves both match source. The
  three locations don't share files, so editing `skills/` alone changes nothing
  an agent actually loads. Then bumps the plugin version and runs `claude plugin update` so
  the installed Claude Code plugin follows once the repo is pushed. Ends with a usage
  report per Claude profile, so each machine can turn off what it never uses.

When to reach for each, in the form agents read: [AGENTS.md](AGENTS.md).
