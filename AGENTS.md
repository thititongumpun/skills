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
| `mfec-kafka-connect` | Editing, adding, deploying, or verifying a Kafka Connect connector config in an MFEC customer pipeline (Debezium source, JDBC sink, SFTP source, house SMTs) across dev/uat/prd; bumping a connector version; migrating a Debezium version; a connector or its sink data is wrong. Validate → diff → deploy → status → IVT checksums, then update the repo README. |
| `mfec-pptx-diagram` | Turning a Mermaid diagram into an editable PowerPoint slide on the MFEC template — including colour-coding nodes by role with a legend and captions, animating a marker along the route, and the comparison table and takeaway box around it. Requires [officecli](https://officecli.ai); the layout-check and animation helpers need `python3`. |
| `n8n-upgrade` | Upgrading a self-hosted docker-compose n8n + `n8nio/runners` stack to a newer release, or rolling one back after an upgrade broke workflows. Map the stack → docs-verified compatibility report (stops for approval; deprecated/removed nodes and env vars get a replacement suggested) → pause triggers + drain running executions (queued resume on startup) → snapshot → bump both tags together → health → resume → active-workflow diff, carried-over executions, smoke run, 10-min execution watch → rollback from the snapshot if anything fails. Needs `docker` and `curl`; `jq` for the diff. |
| `my-facebook-reels-workflows` | Syncing or deploying the Thai-news → Facebook Reels n8n workflows (`news khaosod`, `news thaipbs`, `news sanook`) between the homelab n8n container and a repo's `workflows/` dir. Pull live JSON → back up → drain running executions (Postgres; pause the workflow if busy; queued ones resume on startup) → import over ssh + docker compose → `publish:workflow` → restart (always) → `webhook_entity` check → active-list diff + smoke run → rollback from the backup if anything fails. Needs `ssh` to the homelab; `docker` lives on the host. |
| `mfec-hrdashboard` | Changing, deploying, or verifying any part of the KBank Red Cross HR dashboard (EEAS) pipeline — Debezium CDB → `dbEEAS_Stg`, the HIS/HMIS SFTP path (validator, SFTP source, ksqlDB, JDBC sink), validator alerting, `kafka_operation_script` deploys — across dev/uat/prd. |
| `mfec-timesheet` | User asks for a timesheet / "สรุปงานวันนี้" / what they did today. Collect the day's work (this session, all Claude Code sessions via `scripts/today_prompts.py`, git log) → one `[PLACEHOLDER]` header + short imperative English bullets, one per task, in a code block. |
| `mfec-metrics-perf` | Running, validating, or reporting the BBL Debezium Oracle LogMiner CDC perf test (R0–R6 load runs, observe, reconcile, bottleneck attribution, one-page report vs POC baseline). |
| `peekaboo-teams` | Sending a message to, finding, or opening a Microsoft Teams chat on the user's Mac via the Peekaboo CLI (foreground) — search or scroll to the chat, verify the header and draft by screenshot, then send. **macOS only**; needs `npx` (`@steipete/peekaboo`) with Accessibility + Screen Recording granted. |
| `rabbitmq` | Designing, writing, reviewing, or operating RabbitMQ work — exchanges/queues/bindings, quorum vs classic vs streams, confirms, acks/prefetch, DLX/retry, idempotency, `rabbitmqctl`/`rabbitmqadmin` checks, proving messages flow. Official docs only. |
| `1minhotspot-stack` | Changing, building, shipping, or verifying the 1minhotspot-stack apps (worker, fb-bot, warehouse, studio on homelab compose; web on Cloudflare Workers) — health, logs, backups, rollback. n8n work goes to `my-facebook-reels-workflows` / `n8n-upgrade`. |
| `autopilot` | Self-driving a multi-step task end to end. Needs an agent runtime that can spawn subagents — **Claude Code only** in practice; skip it elsewhere. (A todo tool is used for progress when present; the skill falls back to a reprinted checklist without one.) |
| `yolo` | Running a multi-step task unattended (eating/sleeping) — asks everything up front, then plans/executes via subagents fully silent, skips unsafe actions and logs them. Claude Code only, like autopilot. |
| `repo-heal` | Finding bugs, refactor or simplify wins across a whole repo (any repo). Cheap models review each module in parallel, Fable/Argon (complex) or Opus/Neon (simple) do the final review; checks for missing skills and asks before installing. Claude Code (Gemini reviewers need T3 Code). |
| `explain-repo` | Someone needs to understand a repo they didn't write — "what does this do", onboarding, inheriting a service. Produces a plain-language summary, one architecture diagram (drawn by the external `archify` skill), the external services it depends on, and an explicit list of what could not be determined. Uses CodeGraph (`codegraph init -i` if the repo has no index); degrades to entrypoint reads without it. Read-only. |
| `sync-skill-installs` | Anything under `skills/` in this repo changed, or the user says "reinstall global" / "sync the installs" / "set up context-mode or codegraph". Copies source into `~/.agents/skills/` and `.agents/skills/`, refreshes `skills-lock.json`, verifies both match, installs/repairs context-mode + CodeGraph for every agent (`scripts/setup_agent_tools.py`), then bumps + updates the Claude Code plugin once pushed — the three copies do not share files, so editing `skills/` alone changes nothing an agent loads. |
| `skills-doctor` | A skill here needs a tool that isn't installed, something degraded silently, or you want to know what to install after a fresh clone. Run `scripts/doctor.sh`. |
| `thai` | User types `/thai` / `ไทย` (switch the rest of the session to casual, short Thai with ponytail + i-have-adhd + rtk) or `/thai off` (back to English). |

New skill added to this repo? Add a row here too.
