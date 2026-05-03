# ADR 0003: Approval gate every cycle (no auto-approve)

Date: 2026-05-03
Status: Accepted

## Context

The closed-loop has two production-side-effect points:
1. INSERT new tasks into `seo_os.tasks` queue (after weekly plan)
2. Write patch_plan back to Payload CMS draft (after article-editor produces fix)

Each could be auto-approved (cron just does it) or human-gated (Telegram approve).

## Decision

**Every cycle** requires human approval via Telegram. No auto-approve, even when:
- Cron runs at 6am Monday
- Bucket is "decaying" with high priority_score
- Article-editor produced clean patch_plan

## Reasons

- **Low task volume**: ~5-30 tasks per week per client. Reviewing each is feasible.
- **Cost of error**: A bad refresh task ships wrong content; an unwanted CMS write affects production traffic. Human-in-the-loop catches these.
- **Trust ramp**: As confidence grows, can revisit auto-approve for specific buckets (`decaying` w/ score > 5000 is high-confidence).
- **`approvals.cron_mode: deny`** in Hermes already prevents cron from auto-approving production actions (security constraint).

## Mechanics

- `seo-approval-relay create` writes `seo_os.approvals` row + Telegram message with approval_id
- Gary types `Approve <UUID> [top=N]` or `Reject <UUID>` in Telegram
- `seo-approval-handler` skill on coordinator routes the response to `seo-approval-relay execute|reject`
- Approval action determines downstream behaviour (`topic_approval` → INSERT tasks; `create_cms_draft` → unblock cms task)

## Trade-offs

- **Friction**: Gary has to interact every cycle. Mitigated by markdown preview being scannable in 10 seconds.
- **Latency**: Plan generated 6am Monday but task only runs after Gary wakes up. Acceptable for weekly cadence.

## Future

Could add per-bucket auto-approve thresholds in v2 — e.g., "auto-approve `almost_there` with `top=3`" while still gating `decaying`.
