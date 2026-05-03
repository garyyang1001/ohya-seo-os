# Development Guide

## Repo layout

```
ohya-seo-os/
├── bin/                # 32 CLI helpers (Python / Bash)
├── lib/                # Shared Python modules (seo_os_db.py)
├── migrations/
│   ├── postgres/       # 6 numbered migrations
│   └── neo4j/          # Cypher constraints
├── profiles/           # 9 Hermes profile templates (sanitized)
├── cron/               # Cron job definitions
├── docs/               # Architecture / runbook / decisions
├── payload/            # Payload CMS R2 storage patch + docs
├── tests/              # seo-closed-loop-verify health check
└── scripts/            # Setup / utility scripts
```

## Adding a new helper

1. Create `bin/seo-<name>` (Python or Bash)
2. If Python, use shebang: `#!/Users/garyyang/clients/ohya/venv/bin/python` (adjust path to your venv)
3. Use `lib/seo_os_db.py` for DB access:
   ```python
   import sys
   sys.path.insert(0, '/path/to/lib')
   import seo_os_db
   rows = seo_os_db.query_json("SELECT ... FROM seo_os.x")
   ```
4. `chmod +x bin/seo-<name>`
5. Add to `tests/seo-closed-loop-verify` HELPERS list

## Adding a new bucket → action rule

Edit `bin/seo-next-task-rule`:

```python
BUCKET_RULES = {
    "decaying": ("refresh", "article-editor", "high", "..."),
    # add new entry here
    "your_new_bucket": ("your_task_type", "your_agent", "priority", "summary"),
}
```

Make sure `your_task_type` is in `seo_os.tasks.tasks_type_check` constraint (add migration if needed).

## Adding a new approval action

In `bin/seo-approval-relay`:

```python
def _approve_my_action(approval_id, metadata, top_override):
    # ... do something
    return {
        "ok": True, "subtype": "my_action",
        "audit_extra": {...},
        "event_message": "approved my_action",
    }

APPROVAL_ROUTERS = {
    "topic_approval": _approve_topic_batch,
    "create_cms_draft": _approve_cms_draft,
    "your_new_action": _approve_my_action,
}
```

Make sure `your_new_action` is in `seo_os.approvals.approvals_action_check` constraint.

## Adding a new cron job

```bash
HERMES_HOME=~/clients/<client>/profiles/coordinator \
  hermes cron create \
  --name "ohya-my-job" \
  --deliver local \
  --workdir "/path/to/workdir" \
  "schedule_expression" \
  "prompt for the agent"
```

Schedule examples:
- `every 5m` — every 5 minutes
- `0 4 * * *` — every day 04:00
- `0 6 * * 1` — every Monday 06:00

## Local dev workflow

```bash
# 1. activate venv
source venv/bin/activate

# 2. test a helper
bin/seo-performance-snapshot one some-slug --dry-run

# 3. run health check
bin/seo-closed-loop-verify

# 4. check task queue
bin/seo-os-query recent-tasks

# 5. inspect DB directly
psql ohya_seo_os_local
```

## Hermes profile template structure

Each profile in `profiles/<name>/`:
- `SOUL.md` — agent role / boundaries / triggers (required)
- `config.yaml.template` — Hermes config (fill in secrets locally)
- `skills/content/<skill>/SKILL.md` — skill definitions

## Spec → code traceability

Every code change should reference the spec section it implements:

```python
"""my-helper.py — Brief description.

Closed-loop spec ref: §X.Y
"""
```

Spec lives in `docs/architecture.md`.

## Testing

`tests/seo-closed-loop-verify` runs 34 component-level checks:
- Helper existence + executability
- `--help` works for each Python helper
- PostgreSQL connection + 9 tables + 24 CHECK constraints
- Neo4j 5 constraints
- Credential file paths exist
- Coordinator SOUL has hard rule
- Skills exist
- Cron jobs registered

Run before any release / commit:

```bash
bin/seo-closed-loop-verify
# Expect 34/34 ✅
```
