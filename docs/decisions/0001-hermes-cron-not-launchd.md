# ADR 0001: Hermes cron, not macOS launchd

Date: 2026-05-03
Status: Accepted

## Context

Closed-loop scheduling needs daily/weekly/hourly triggers. Two options:
1. macOS `launchd` (`~/Library/LaunchAgents/*.plist`)
2. Hermes built-in cron (`tools/cronjob_tools` + per-profile `cron/jobs.json`)

## Decision

Use Hermes built-in cron.

## Reasons

- **Per-profile isolation**: Cron storage at `~/clients/<client>/profiles/coordinator/cron/jobs.json`. Switching client = switching cron set.
- **Same runtime**: Cron tick runs in the long-lived coordinator gateway. No extra system service to manage.
- **Same toolchain**: Cron prompts run as agent turns with full tool access. No separate scripting language.
- **Cross-platform**: Works on Linux too (launchd is macOS-only).
- **Built-in security**: Hermes scans cron prompts for prompt-injection patterns before each run.

## Trade-offs

- **Coordinator gateway must stay running** for cron to fire. macOS launchd would survive coordinator crashes.
- Mitigation: Coordinator is itself a launchd-managed service (`com.hermes.gateway.<profile>`), so crashes auto-restart.

## SWARM clarification

NousResearch Hermes does not have a "SWARM" scheduler. The string "swarm" in `tools/delegate_tool.py` refers to **cc-swarm-parity** — a feature that mirrors Claude Code's overlay output, not a scheduling architecture.

For multi-agent dispatch, Hermes uses `delegate_task` (in-process spawn) and `cronjob` (scheduled spawn).
