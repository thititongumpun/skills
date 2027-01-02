---
name: skills-doctor
argument-hint: "[--fix]"
description: Check which repo skills work on this machine — reports dead or degraded skills with exact install commands without installing anything. Use when a tool is missing, after fresh setup, or for "what do I need to install", "why isn't a skill working", or "/skills-doctor".
---

# Skills doctor

```bash
scripts/doctor.sh              # report
scripts/doctor.sh --fix        # offer to run the safe installs, one y/N each
scripts/doctor.sh --skills     # hook mode: only missing third-party skills; quiet when none, exit 2 when some
```

Exits `1` when a hard dependency is missing and some skill is therefore dead,
`0` otherwise. Soft misses don't turn it red — a doctor that shows red on a
healthy machine gets ignored within a week.

`--fix` only ever runs user-prefix package managers (`brew`, `npm -g`,
`scoop`, `uv tool`). Anything needing `sudo`, a `curl … | sh` pipe, or a
`/plugin install` is printed for the user to run themselves, even if they say
yes. With no terminal to prompt at, it prints every command and runs nothing.

## What it can't see, and why that matters

The script probes binaries and installed plugins. **A shell cannot see
Claude's tool list**, so subagents, `AskUserQuestion`, `TodoWrite`,
`Artifact`, and `WebFetch`/`WebSearch` are not checked and are not faked as
rows — a `command -v AskUserQuestion` check would be a lie that reads as
reassurance.

That gap is why the `/skills-doctor` command exists: it runs this script and
then reports the harness half from the agent's own tool list. If you're
running the script directly, that section is yours to check.
