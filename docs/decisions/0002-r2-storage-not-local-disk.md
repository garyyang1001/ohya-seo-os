# ADR 0002: Cloudflare R2 for Payload Media, not local disk

Date: 2026-05-03
Status: Accepted

## Context

Payload CMS Media collection initially used `staticDir: 'media'` (local disk inside the container). Three problems:
1. Zeabur container restarts wipe the local volume → file URLs return HTTP 404
2. Multi-instance deploys can't share local disk
3. No backup / replication

## Options

| Option | Pros | Cons |
|---|---|---|
| Zeabur persistent volume | No code change | Vendor lock; container-coupled |
| Vercel Blob | Simple Payload plugin | $5/month over 0.5GB free tier |
| **Cloudflare R2** | 10GB/month free; no egress fees; S3-compatible | Need Cloudflare account |
| AWS S3 | Mature ecosystem | Egress costs; AWS account |

## Decision

Use Cloudflare R2 via `@payloadcms/storage-s3` plugin.

## Reasons

- Free tier covers expected media volume (10GB/month, ~10000 article images)
- No egress fees (vs S3) — important for serving traffic
- S3-compatible — can swap to AWS / MinIO with config change
- Payload official plugin support

## Implementation

See `payload/r2-setup.md` for full setup. Code change in `payload/payload.config.ts.diff`.

## Migration

For existing media docs whose files were lost (HTTP 404 from old `staticDir`):
- Option A: Delete DB record, re-upload through Payload Admin or `cms-draft-executor`
- Option B: Manually upload files to R2 bucket matching DB filenames
