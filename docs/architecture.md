# Ohya SEO Closed Loop v1 — 完整企劃書

更新時間：2026-05-03
作者：Claude Code（依 Gary 指示「規劃 → 開發 → 測試 → 比對 → 收尾」工作流）
專案目標：把 Ohya SEO Module 變成一條真正能自動運作的閉環，並把所有產出 commit 成獨立 GitHub repo

---

## 0. 一句話結論

把 GSC 成效追蹤、自動派工、員工修文、寫回 Payload、N 天後重追蹤，**串成一條 cron-driven + Telegram approval gate 的閉環**，全程在 Hermes 內運作（不依賴 macOS launchd），最後做成獨立 GitHub repo `ohya-seo-os`。

---

## 1. 需求與限制（Gary 明確指示）

| 需求 | 我怎麼處理 |
|---|---|
| 用 Hermes 排程（不用 macOS launchd） | 使用 `cronjob` tool + Hermes 內建 `cron/scheduler.py`（gateway 自動 tick）|
| 每次 approval 都要 Gary 看 | cron 只跑到 plan，產 plan 後 Telegram 推給 Gary，按 approve 才 INSERT |
| Payload Media 404 自己解決 | 走 Cloudflare R2（`@payloadcms/storage-s3`），需 Gary 給 R2 credentials + Zeabur env vars |
| GitHub repo 獨立 | 建 `ohya-seo-os` repo，含 bin / lib / migrations / docs / cron / tests |
| 完成後再做 | 先研究 → 寫 spec → 開發 + 比對 → push GitHub |

---

## 2. 目標閉環（10 環節）

```
┌─────────────────────────────────────────────────────────────┐
│  ① cron 04:00 觸發 → seo-performance-snapshot all          │
│  ② 寫進 seo_os.performance_snapshots（28d / 90d）           │
│  ③ 自動算 bucket（healthy / decaying / almost_there / ...） │
├─────────────────────────────────────────────────────────────┤
│  ④ cron 週一 06:00 觸發 → seo-next-task-rule plan           │
│  ⑤ Telegram 推 plan 給 Gary，等 approve                     │
│  ⑥ Gary approve → INSERT seo_os.tasks（status=pending）    │
├─────────────────────────────────────────────────────────────┤
│  ⑦ coordinator queue-pickup 每 30 分掃 pending tasks        │
│      → 派 article-editor / link-finder                      │
│  ⑧ 員工跑 audit → 產 patch_plan / fix_queue artifact        │
│  ⑨ 自動派 cms-draft-executor 把 patch 寫回 Payload draft     │
│      → Telegram 推 draft preview，等 Gary approve publish   │
│  ⑩ Gary approve → publish；標 task done                    │
├─────────────────────────────────────────────────────────────┤
│  ⑪ cron 每天 04:30 → seo-performance-effect-check           │
│      對「修過 ≥ 28 天」的文章重抓 GSC，比對 before/after     │
│  ⑫ 修了沒效 → 降 priority、改 task type 為 cannibalization  │
│      （priority-decay logic in next_task_rule v2）          │
│  ⑬ 每週日 12:00 → 推週報摘要到 Telegram                     │
└─────────────────────────────────────────────────────────────┘
                       ↑                              │
                       └──── loop back to ① ─────────┘
```

---

## 3. 架構（誰做什麼）

### 3.1 已存在（不動）
- 9 個 profile：coordinator / 8 sub-agents
- 28+ helpers in `~/clients/ohya/bin/`
- PostgreSQL `seo_os` schema（9 表 + 003-006 migrations 已 apply）
- Neo4j（5 UNIQUE constraints 已 apply）
- ohya venv + psycopg
- coordinator hard routing rule
- cua-driver MCP（9 profiles）

### 3.2 本次要建（dev work）
| 元件 | 檔案 / 位置 | 用途 |
|---|---|---|
| **Cron jobs** | hermes cron storage（透過 `cronjob` tool 建） | 排程 ①④⑪⑬ |
| **approval-gate workflow** | `~/clients/ohya/bin/seo-approval-relay`（新）+ skill | ⑤ Telegram 推 plan、收 approve 後 create |
| **queue-pickup skill** | `profiles/coordinator/skills/content/seo-queue-pickup/SKILL.md`（新） | ⑦ coordinator 自動派工 |
| **effect-check helper** | `~/clients/ohya/bin/seo-performance-effect-check`（新） | ⑪ before/after 比較 |
| **priority-decay logic** | 修改 `bin/seo-next-task-rule`（v2） | ⑫ 修不好降級 |
| **cms-draft wire-up** | 改 `cms-draft-executor` SOUL + skill | ⑨ 自動接 patch_plan |
| **Payload R2 storage** | 改 `ohya-payload/src/payload.config.ts` + 加 plugin | 解 ⑨ ops blocker |
| **GitHub repo** | 新 `ohya-seo-os/` | 開源化 + 文件化 |

---

## 4. Cron job 配置（Hermes 內建）

### 排程清單
```yaml
JOB-1  every 1d at 04:00  seo-performance-snapshot all --limit 200
                          → 寫進 seo_os.performance_snapshots
                          → deliver=local

JOB-2  every Mon at 06:00  seo-next-task-rule plan
                           → 整合結果，呼叫 seo-approval-relay
                           → deliver=telegram (推給 Gary)

JOB-3  every 1d at 04:30  seo-performance-effect-check
                          → 對「修過 >= 28 天」的文章 effect 比對
                          → 寫進 seo_os.workflow_events

JOB-4  every Sun at 12:00  整合週報
                           → bucket 分布 + 已修 / 未修 / 修了沒效統計
                           → deliver=telegram
```

### Cron job 建立指令（在 coordinator 端透過 `cronjob` tool）
```python
cronjob(
    action="create",
    schedule="0 4 * * *",
    name="ohya-gsc-daily-snapshot",
    script="/Users/garyyang/clients/ohya/bin/seo-performance-snapshot all --limit 200",
    prompt="檢查 stdout，若有 ok=False 寫 workflow_event 警示。",
    enabled_toolsets=["terminal", "memory"],
    deliver="local",
    workdir="/Users/garyyang/clients/ohya",
)
```

每個 cron job 都附帶一個 LLM 處理步驟（用 prompt + script），讓 cron 不只是執行，還做最小的「結果整合 → 寫 memory」。

---

## 5. Approval gate 工作流

### 設計
```
JOB-2 cron 觸發
  ↓
seo-next-task-rule plan --limit 30 → JSON output
  ↓
seo-approval-relay：
  - 寫一份 markdown 預覽（buckets + top 10 candidates）
  - 用 Hermes send_message tool 推到 Telegram
  - 訊息含一個 approval_id（寫進 seo_os.approvals status=pending）
  ↓
Gary 看 Telegram，回「Approve <approval_id>」或「Reject <approval_id>」
  ↓
coordinator 看到 approve message：
  - 標 approval status=approved
  - 跑 seo-next-task-rule create --top N（N 是 Gary 在 message 指定，預設 5）
  - INSERT 進 seo_os.tasks
  ↓
JOB queue-pickup 自動派工
```

### 設計重點
- 不靠 Telegram inline button（容易 timeout / lost）
- 用「打字回 Approve <approval_id>」的方式 — 簡單、可追溯
- approval_id 進 seo_os.approvals 表 = 永遠有紀錄
- Hermes `cron_mode: deny` 對 approval 的限制 → 用「Telegram message → coordinator turn → create」這條路繞過

---

## 6. Payload Media 修法（解 ⑨）

### Root cause
`ohya-payload/src/collections/Media.ts:11` 的 `staticDir: 'media'` 寫進 container 本機 disk，Zeabur container 重啟檔案掉 → file URL 404。

### 解法：Cloudflare R2
```bash
# Step 1: 安裝
cd ~/clients/ohya/repos/ohya-payload
pnpm add @payloadcms/storage-s3 @aws-sdk/client-s3

# Step 2: 改 payload.config.ts
import { s3Storage } from '@payloadcms/storage-s3'

plugins: [
  s3Storage({
    collections: {
      media: { disableLocalStorage: true },
    },
    bucket: process.env.R2_BUCKET!,
    config: {
      endpoint: `https://${process.env.R2_ENDPOINT}`,
      credentials: {
        accessKeyId: process.env.R2_ACCESS_KEY_ID!,
        secretAccessKey: process.env.R2_SECRET_ACCESS_KEY!,
      },
      region: 'auto',
      forcePathStyle: true,
    },
  }),
]

# Step 3: Gary 提供 R2 設定
# - R2 bucket 名稱（建議：ohya-media）
# - R2 access key id + secret
# - R2 endpoint（不含 https://，例如 abc123.r2.cloudflarestorage.com）

# Step 4: Zeabur dashboard 加 4 個 env vars
R2_BUCKET=ohya-media
R2_ENDPOINT=<your-account>.r2.cloudflarestorage.com
R2_ACCESS_KEY_ID=...
R2_SECRET_ACCESS_KEY=...

# Step 5: Redeploy Payload
# Step 6: 重新上傳 hero.png + logo.svg（之前的 DB 紀錄要刪重建）
# Step 7: 確認 file URL 200
```

### 卡 Gary 的 input
- ✅ 我能改 ohya-payload code
- ❌ Gary 必須：申請 R2 帳號、產 access key、Zeabur dashboard 設 4 個 env vars、redeploy

---

## 7. GitHub Repo 結構

```
ohya-seo-os/
├── README.md                      # quick start, architecture, badges
├── LICENSE                        # MIT
├── .gitignore                     # exclude secrets, sessions, logs, venv
├── docs/
│   ├── architecture.md           # 10-step closed loop full diagram
│   ├── runbook.md                # daily ops, troubleshooting
│   ├── development.md            # how to add new helper / agent
│   └── decisions/
│       ├── 0001-use-postgresql-not-sqlite.md
│       ├── 0002-use-r2-storage.md
│       └── 0003-cron-via-hermes-not-launchd.md
├── bin/                           # all helpers (chmod +x)
│   ├── seo-performance-snapshot
│   ├── seo-performance-compare
│   ├── seo-next-task-rule
│   ├── seo-performance-effect-check
│   ├── seo-approval-relay
│   ├── seo-lifecycle-sync
│   └── ... (其他既有 helpers)
├── lib/
│   ├── seo_os_db.py              # shared PG helper
│   └── ...
├── migrations/
│   ├── postgres/
│   │   ├── 001_create_seo_os_core.sql
│   │   ├── 002_create_seo_os_lifecycle.sql
│   │   └── ... (003-006)
│   └── neo4j/
│       └── neo4j_constraints_v1.cypher
├── profiles/                      # Hermes profile templates (sanitized)
│   ├── coordinator/
│   │   ├── SOUL.md
│   │   ├── config.yaml.template  # 不含 secrets
│   │   └── skills/content/seo-queue-pickup/SKILL.md
│   ├── article-editor/
│   ├── cms-draft-executor/
│   ├── ...
├── cron/
│   └── jobs.yaml                 # cron job definitions for hermes cron import
├── payload/
│   └── storage-r2-patch.diff     # patch for ohya-payload Media collection
├── tests/
│   ├── test_helpers.sh           # smoke tests
│   └── ...
└── scripts/
    ├── setup.sh                  # one-shot setup
    └── verify-closed-loop.sh     # verify all components healthy
```

### .gitignore（守住的東西）
```
# secrets
.env
.env.local
.env.production
~/.credentials/
**/auth.json
**/.credentials/

# sessions / memory / logs（每個 profile 自己的）
profiles/*/sessions/
profiles/*/memories/
profiles/*/logs/
profiles/*/state.db*
profiles/*/cache/

# venv
venv/
.venv/
__pycache__/

# OS / IDE
.DS_Store
.vscode/
.idea/

# generated outputs
priority-scans/
*.tmp
```

---

## 8. 開發 / 比對工作流（Gary 要求）

```
For each task in TaskList (按 ID 順序):
    1. TaskUpdate(taskId, in_progress)
    2. 寫實作（code / config / docs）
    3. 跑測試（dry-run + smoke + unit if applicable）
    4. 比對本 spec 對應章節 — 是否符合預期
       - 不符合 → 修實作 / 修 spec（標清楚哪個改）
    5. TaskUpdate(taskId, completed)
    6. 進入下一個 task
```

每個 task 完成都會：
- 在實作檔案頂部留 `# Closed-loop spec ref: §X.Y` 引用
- 在 task metadata 寫 `verification_method` 跟 `result`

---

## 9. 待辦清單（總覽）

對應 TaskList #1 - #14：

| ID | 範圍 | spec ref | 預期工作量 |
|---|---|---|---|
| 1 | Research Hermes scheduler | §4 | 30 min ✅ |
| 2 | Research Payload Media 404 | §6 | 30 min ✅ |
| 3 | 寫本 spec | §all | 60 min（進行中） |
| 4 | Hermes cron jobs 建立 | §4 | 60 min |
| 5 | Approval gate workflow | §5 | 90 min |
| 6 | Coordinator queue-pickup skill | §3.2 | 60 min |
| 7 | seo-performance-effect-check | §3.2 | 60 min |
| 8 | next-task-rule v2 priority-decay | §3.2 | 45 min |
| 9 | Payload R2 storage 修 | §6 | 60 min（部分卡 Gary）|
| 10 | cms-draft-executor 接 patch_plan | §3.2 | 60 min |
| 11 | E2E test 1 篇文章 | §all | 60 min |
| 12 | GitHub repo 初始化 | §7 | 45 min |
| 13 | README + docs | §7 | 60 min |
| 14 | git commit + push | §7 | 30 min |
| **總計** | | | **約 12 hr** |

---

## 10. 已知限制 / 卡點 / 假設

### 限制
- Hermes cron 只在 long-running gateway 運作時觸發 — coordinator gateway 必須一直跑
- Payload Media 修法卡 Gary 的 R2 ops decision
- 跑滿 12 hr 工作量會涉及多個 session split — 我會用 byterover memory + spec doc + TaskList 維持狀態

### 假設
- Gary 在 Zeabur 有 dashboard access（能加 env var + redeploy）
- Gary 要 / 已有 Cloudflare 帳號（能開 R2 bucket）
- 用 `gh` CLI 能 auth Gary GitHub account（push repo 時驗證）

### 三個 Gary 必須提供 / 操作的 input
1. **R2 credentials**（4 個 env var）— Task #9 需要
2. **Zeabur 重新部署**（改 code 後）— Task #9 需要
3. **第一次 approval 在 Telegram 試水**（驗證 approval gate）— Task #5 / #11 需要

---

## 11. 安全旗標（全程必達）

```
production_touched     : 只在 Task #9 / #11，且只走 R2 + Payload draft（非 publish）
secret_printed         : 永遠 false
git_push to ohya 主 repo: 不會 push 到 ohya-payload 主 repo（除非 Gary 明示）
git_push to ohya-seo-os : Task #14 才做，且 secret scan 過
deploy / Zeabur env    : Gary 親自操作，不由 agent
direct DB write to Zeabur: 永遠 false
```

---

## 12. 完成定義

```
Definition of Done（v1）:
  ✅ Tasks #1-#14 全部 completed
  ✅ Cron 4 個 job 在 ohya-coordinator 排程中（list 看得到）
  ✅ E2E 試 1 篇文章從 ① 跑到 ⑪（不含 publish）跑通
  ✅ GitHub repo 推上去 + README 寫完
  ✅ secret scan 通過
  ✅ Gary 親自在 Telegram 走過一次 approval gate
```

不在 v1 範圍：
- 修了沒效自動降 priority 的「2 次以上」邏輯（v2）
- 新主題自動發現（v2）
- 公司其他部門 OS（v3+）

---

## 13. References

- Hermes cron source: `/Volumes/HermesArchive/HermesRuntime/.hermes/hermes-agent/cron/`
- Payload R2 guide: https://bridger.to/payload-r2
- Payload storage docs: https://payloadcms.com/docs/upload/storage-adapters

---

**spec 完成。下一步：開始 Task #4。每完成一個 task 都會回來標註對應 §章節，確認與 spec 對齊。**
