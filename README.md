# Ohya SEO OS

> An AI-native SEO closed-loop system built on Hermes Agent framework — automate the full content lifecycle: GSC performance tracking → article-level intervention → CMS write-back → effect verification.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Hermes](https://img.shields.io/badge/Hermes-v2026.4.30+-blue)](https://github.com/NousResearch/hermes-agent)
[![Status](https://img.shields.io/badge/status-v1-green)]()

---

## What it does

Imagine giving 8 specialised AI agents a SEO department. They:

1. **Watch GSC daily** — pull 28d / 90d performance for every published article
2. **Classify** — bucket into `decaying / stale / almost_there / zombie / unranked / healthy / needs_review`
3. **Plan weekly** — propose intervention tasks (refresh / cannibalization scan / internal-link fix) ranked by impact
4. **Wait for human** — Telegram approval gate (every cycle, by design)
5. **Dispatch** — coordinator picks pending tasks from queue, hands off to specialist agents
6. **Execute** — `article-editor` produces patch_plan.json, `link-finder` finds internal-link opportunities, `cms-draft-executor` writes back to Payload CMS as draft (production-write gated by approval)
7. **Verify** — 28 days later, fresh snapshot vs baseline → did the fix actually help?
8. **Decay** — if intervention failed, demote priority or switch to root-cause scan

All driven by Hermes cron (no `launchd`), all approval-gated for production side-effects, all logged to PostgreSQL operational schema.

---

## Architecture (10 environments closed loop)

```
[GSC API]──daily 04:00──→ snapshot ──→ classify
                                       │
[weekly Mon 06:00]──plan──→ approval gate ──Telegram──→ Gary
                                                         │
                                       ┌─────────────────┘
                                       ▼ "Approve <id>"
                                INSERT seo_os.tasks (pending)
                                       │
                              [queue pickup] ──→ article-editor / link-finder
                                       │
                              produces patch_plan / fix_queue artifact
                                       │
[hourly cms-draft-dispatch]──awaiting_approval──Telegram──→ Gary
                                                            │
                                                            ▼
                                       cms-draft-executor → Payload draft (R2 storage)
                                                                │
[28-day later effect-check]←──baseline vs latest GSC ──── done
                                       │
                              priority-decay → next plan
```

Full architecture: [docs/architecture.md](docs/architecture.md)

---

## Quick start

### Prerequisites
- macOS (or Linux) with PostgreSQL 17+
- Docker (for Neo4j)
- Python 3.11
- [Hermes Agent](https://github.com/NousResearch/hermes-agent) installed
- Google Search Console OAuth credentials
- Payload CMS instance + Cloudflare R2 (for media storage)

### Setup

```bash
# 1. Clone
git clone https://github.com/<you>/ohya-seo-os.git
cd ohya-seo-os

# 2. Build Python venv
python3.11 -m venv venv
venv/bin/pip install psycopg[binary] google-api-python-client google-auth-oauthlib

# 3. Setup PostgreSQL
createdb ohya_seo_os_local
for f in migrations/postgres/*.sql; do
  psql -d ohya_seo_os_local -f "$f"
done

# 4. Setup Neo4j (Docker)
docker run -d --name ohya-neo4j -p 7477:7474 -p 7690:7687 \
  -e NEO4J_AUTH=neo4j/your_password \
  neo4j:5
bin/neo4j-query "$(cat migrations/neo4j/neo4j_constraints_v1.cypher)"

# 5. Setup credentials
mkdir -p ~/.credentials/
# - Put GSC OAuth token at ~/.credentials/gsc-token.json
# - Put Payload admin login at ~/.credentials/payload-admin.env

# 6. Setup .env.local
cat > data/seo-os/.env.local <<EOF
SEO_OS_DATABASE_URI=postgresql://user@localhost:5432/ohya_seo_os_local
EOF

# 7. Verify
bin/seo-closed-loop-verify
# 應該看到 34/34 ✅
```

### Hermes profile setup

For each profile under `profiles/`:

```bash
mkdir -p ~/clients/<your-client>/profiles/<profile>
cp profiles/<profile>/SOUL.md ~/clients/<your-client>/profiles/<profile>/
cp profiles/<profile>/config.yaml.template ~/clients/<your-client>/profiles/<profile>/config.yaml
# Fill in real secrets in config.yaml
```

### Cron jobs

```bash
HERMES_HOME=~/clients/<your-client>/profiles/coordinator hermes cron import cron/jobs.example.json
```

---

## Components

### CLI helpers (`bin/`)

| Helper | Purpose |
|---|---|
| `seo-performance-snapshot` | Pull GSC 28d/90d data → write to `performance_snapshots` |
| `seo-performance-compare` | List articles by bucket / show single-slug history |
| `seo-next-task-rule` | Build intervention plan; `create` to actually INSERT (with priority-decay v2) |
| `seo-performance-effect-check` | Compare before/after intervention (improved/unchanged/worsened) |
| `seo-approval-relay` | Approval gate: handles topic_approval + create_cms_draft |
| `seo-queue-pickup` | Dispatcher: dispatch pending tasks to assigned agents |
| `seo-cms-draft-dispatch` | Bridge: article-editor patch_plan → cms-draft-executor task + approval gate |
| `seo-lifecycle-sync` | Neo4j Article → PostgreSQL article_lifecycle |
| `seo-closed-loop-verify` | Health check (34 component checks) |
| `content-priority` | Whole-site SEO priority scan (legacy, still useful) |

### Profiles (`profiles/`)

9 Hermes profiles：
- **coordinator** — dispatcher + approval handler + queue pickup (with hard routing rule: dev/infra → external)
- **article-editor** — old article audit / patch_plan / fix_queue
- **cms-draft-executor** — write back to Payload CMS draft
- **link-finder** — external link verification
- **media-asset-generator** — image generation for posts
- **outline-planner** — article outline
- **seo-graph** — Neo4j knowledge graph queries
- **topic-researcher** — topic research
- **writer** — article writing

### Migrations
- PostgreSQL: 6 numbered migrations (001-006) in `migrations/postgres/`
- Neo4j: 5 UNIQUE constraints in `migrations/neo4j/`

### Cron (`cron/jobs.example.json`)
4 default Hermes cron jobs:
- `0 4 * * *` daily GSC snapshot
- `0 6 * * 1` weekly next_task plan + approval gate
- `30 4 * * *` daily effect-check
- `0 * * * *` hourly cms-draft-dispatch

---

## Documentation

- [docs/architecture.md](docs/architecture.md) — Full closed-loop spec (10 environments)
- [docs/runbook.md](docs/runbook.md) — Day-to-day ops + E2E procedure
- [payload/r2-setup.md](payload/r2-setup.md) — Payload CMS Cloudflare R2 storage setup

---

## Design decisions

- **Hermes cron, not macOS launchd** — Cron storage per-HERMES_HOME, ticker runs in coordinator gateway, no extra system service.
- **Approval gate every cycle** — Not auto-approve. Gary types `Approve <id>` in Telegram each time.
- **Priority decay (v2 logic)** — Articles where past intervention failed get demoted; ≥ 2 failures switch to cannibalization scan.
- **Production write strictly gated** — `cms-draft-executor` writes to Payload only after explicit approval; `_status='draft'` always; never auto-publish.
- **Hard routing rule on coordinator** — Coordinator refuses dev/infra tasks (refactor / migration / code change), routes those to external Claude Code instance.

---

## Limitations / not in v1

- ❌ Auto-publish (everything stays as Payload `_status='draft'`, manual publish via Admin)
- ❌ Auto-discovery of new topics (out of scope)
- ❌ Weekly digest report
- ❌ Multi-tenant (single coordinator, single client)
- ❌ FB / Reddit social listening signals
- ❌ Dashboards (use `bin/seo-os-query` CLI for now)

---

## Acknowledgements

- Built on [Hermes Agent](https://github.com/NousResearch/hermes-agent) by NousResearch
- Storage: [Payload CMS](https://payloadcms.com/) v3 + Cloudflare R2
- Performance data: Google Search Console API

---

## License

MIT — see [LICENSE](LICENSE).
