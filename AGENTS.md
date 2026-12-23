# Skills

For agents without native skill discovery (Codex, Cursor, Gemini CLI, Copilot,
Amp, …). Read the matching `SKILL.md` **in full before acting** when a task
fits one of the descriptions below, then follow it.

Paths: `.agents/skills/<name>/SKILL.md` when installed with
`npx skills@latest add thititongumpun/skills`, or `skills/<name>/SKILL.md`
when working inside this repo.

| Skill | Read it when |
| --- | --- |
| `confluent-kafka-admin` | Administering, provisioning, securing, scaling, upgrading, or troubleshooting a Kafka/Confluent cluster; `confluent` CLI, Confluent Cloud API, or Confluent Terraform provider work. |
| `confluent-kafka-developer` | Designing, writing, or reviewing Kafka application work — producers/consumers, Streams, Connect, ksqlDB, Flink — plus explaining concepts and diagramming flows. |
| `fetch-403` | A fetch tool returns 403 / an empty body / a bot-check page on a URL you still need. |
| `debezium` | Choosing, comparing, or upgrading a Debezium / Confluent CDC connector for any database (MySQL, PostgreSQL, SQL Server, Oracle, Db2, MongoDB, …) on any Debezium series — ranked recommendation with official-doc citations; Debezium vs Confluent-native (Oracle CDC / XStream); release-note-driven upgrade lists. |
| `n8n-upgrade` | Upgrading a self-hosted docker-compose n8n + `n8nio/runners` stack to a newer release, or rolling one back after an upgrade broke workflows. Map the stack → docs-verified compatibility report (stops for approval; deprecated/removed nodes and env vars get a replacement suggested) → pause triggers + drain running executions (queued resume on startup) → snapshot → bump both tags together → health → resume → active-workflow diff, carried-over executions, smoke run, 10-min execution watch → rollback from the snapshot if anything fails. Needs `docker` and `curl`; `jq` for the diff. |
| `my-facebook-reels-workflows` | Syncing or deploying the Thai-news → Facebook Reels n8n workflows (`news khaosod`, `news thaipbs`, `news sanook`) between the homelab n8n container and a repo's `workflows/` dir. Pull live JSON → back up → drain running executions (Postgres; pause the workflow if busy; queued ones resume on startup) → import over ssh + docker compose → `publish:workflow` → restart (always) → `webhook_entity` check → active-list diff + smoke run → rollback from the backup if anything fails. Needs `ssh` to the homelab; `docker` lives on the host. |
| `peekaboo-teams` | Sending a message to, finding, or opening a Microsoft Teams chat on the user's Mac via the Peekaboo CLI (foreground) — search or scroll to the chat, verify the header and draft by screenshot, then send. **macOS only**; needs `npx` (`@steipete/peekaboo`) with Accessibility + Screen Recording granted. |
| `rabbitmq` | Designing, writing, reviewing, or operating RabbitMQ work — exchanges/queues/bindings, quorum vs classic vs streams, confirms, acks/prefetch, DLX/retry, idempotency, `rabbitmqctl`/`rabbitmqadmin` checks, proving messages flow. Official docs only. |
| `1minhotspot-stack` | Changing, building, shipping, or verifying the 1minhotspot-stack apps (worker, fb-bot, warehouse, studio on homelab compose; web on Cloudflare Workers) — health, logs, backups, rollback. n8n work goes to `my-facebook-reels-workflows` / `n8n-upgrade`. |
| `debug-fix` | Diagnose a specific failure, plan a repair, test and verify it. Supports diagnosis-only, plan-only and bounded retries with model failover. |
| `devflow` | Guide feature work from idea to PR with automatic model failover, debug-fix for unexpected failures, metric-loop for numeric optimization, verification and review. |
| `metric-loop` | Iterative numeric-goal optimization loop on any agent (daytime watched or overnight via `yolo`) — lock metric/guardrails/budget, baseline with noise floor, try one hypothesis per iteration on an isolated branch, keep/commit only verified gains beyond noise, revert misses, log Worked/Didn't work in `MEMORY.md`, compact at `min(400k, model limit)`. |
| `autopilot` | Self-driving a multi-step task end to end. Needs an agent runtime that can spawn subagents — **Claude Code only** in practice; skip it elsewhere. (A todo tool is used for progress when present; the skill falls back to a reprinted checklist without one.) |
| `yolo` | Running a multi-step task or an overnight numeric-goal optimization loop (via `metric-loop`) unattended (eating/sleeping) — asks everything up front, then plans/executes or loops hypotheses keeping only verified metric gains fully silent, logs Worked/Didn't work to `MEMORY.md`, compacts at `min(400k, model limit)`, and skips/logs unsafe actions for morning review. Claude Code only, like autopilot. |
| `repo-heal` | Finding bugs, refactor or simplify wins across a whole repo (any repo), then locking the fixes in (lint/CI rules, AGENTS.md lines, ADRs) so future agents keep the standard. Cheap models review each module in parallel, Fable/Argon (complex) or Opus/Neon (simple) do the final review; checks for missing skills and asks before installing. Claude Code (Gemini reviewers need T3 Code). |
| `explain-repo` | Someone needs to understand a repo they didn't write — "what does this do", onboarding, inheriting a service. Produces a plain-language summary, one architecture diagram (drawn by the external `archify` skill), the external services it depends on, and an explicit list of what could not be determined. Uses CodeGraph (`codegraph init -i` if the repo has no index); degrades to entrypoint reads without it. Read-only. |
| `sync-skill-installs` | Anything under `skills/` in this repo changed, or the user says "reinstall global" / "sync the installs" / "set up context-mode or codegraph". Copies source into `~/.agents/skills/` and `.agents/skills/`, refreshes `skills-lock.json`, verifies both match, installs/repairs context-mode + CodeGraph for every agent (`scripts/setup_agent_tools.py`), then bumps + updates the Claude Code plugin once pushed — the three copies do not share files, so editing `skills/` alone changes nothing an agent loads. |
| `skills-doctor` | A skill here needs a tool that isn't installed, something degraded silently, or you want to know what to install after a fresh clone. Run `scripts/doctor.sh`. |
| `thai` | User types `/thai` / `ไทย` (switch the rest of the session to casual, short Thai with ponytail + i-have-adhd + rtk) or `/thai off` (back to English). |
| `context-diet` | Cutting Claude Code token/context bloat — scans plugin, skill and MCP usage (`scripts/scan.py`), lists each with call count + last-used date, lets the user tick what to turn off and which response styles to keep, then applies only those picks with backups and undo commands. Claude Code only. |

New skill added to this repo? Add a row here too.
