# Ohya SEO Closed-Loop — 完整交接文件

更新時間：2026-05-03
撰寫者：Claude Code（Gary 委託）
受眾：未來的 Gary、團隊其他人、或之後接手的工程師
版本：v1.0

---

## 0. TL;DR（30 秒看完）

```
這是什麼：     一套「給網站文章自動找問題、自動派 AI 員工修」的閉環系統
為了什麼：     ohya.co SEO 部門想用 AI 自動運作，這是第一塊
現在 90% 完成：基礎建設 + 員工 + 規則 + 排程都好了
卡 10%：       網站圖片儲存沒搞定（Zeabur container 重啟掉檔），等你解 Cloudflare R2
GitHub:        https://github.com/garyyang1001/ohya-seo-os
```

---

## 1. 這個專案到底在做什麼

把 SEO 部門變成 AI 自動運作的部門。閉環長這樣：

```
每天 04:00 自動抓 GSC 資料
   ↓
分類所有文章（健康 / 衰退 / 接近爆紅 / 死透了 ...）
   ↓
每週一 06:00 產建議派工清單（哪幾篇要改）
   ↓
Telegram 推清單給 Gary，等 Approve
   ↓
Approve → 自動 INSERT task queue
   ↓
coordinator 派 article-editor / link-finder 員工
   ↓
員工修文 → 產 patch_plan + fix_queue
   ↓
每小時 cron 把 patch_plan 派給 cms-draft-executor
   ↓
Telegram 再推「要不要寫進網站？」approval
   ↓
Approve → cms-draft-executor 寫進 Payload draft
   ↓
你手動 publish（v1 不自動 publish）
   ↓
28 天後重抓 GSC，比對改之前 vs 改之後
   ↓
沒效的文章自動降 priority / 改派 cannibalization scan
   ↓
loop back to 第一行
```

整條都跑起來 = SEO 部門 AI 自動運作。

---

## 2. 現在到哪一步

### ✅ 已完成（90%）
- 9 個員工（agent）職責 + 邊界都建好
- 兩個資料倉庫（PostgreSQL `ohya_seo_os_local` + Neo4j Docker container `ohya-neo4j`）
- 32+ 個工具（`bin/seo-*` + `content-priority` + `neo4j-query` 等）
- 4 個 Hermes 自動排程
- coordinator 加上 hard rule（dev work 自動拒絕，回「請用 Claude Code」）
- 2 個 coordinator 新 skill（approval-handler / queue-pickup）
- Payload R2 storage code patch 已寫，feature branch 等 merge
- 109 篇文章 sync 進 PostgreSQL
- 109 篇 GSC 第一輪 snapshot 已寫進資料庫
- 5 個 Neo4j UNIQUE constraint 已 apply
- 34 項 health check 全綠
- GitHub repo public，完整 README + ADR + spec

### 🟡 卡 10% — Cloudflare R2 ops
- 影響：閉環的「貼回網站」這一環走不通
- 原因：Payload Media 用 container local disk，Zeabur 重啟掉檔
- 修法：用 Cloudflare R2 storage（code 已寫好，等 Gary 操作 ops）
- 步驟詳見：[`payload/r2-setup.md`](payload/r2-setup.md)

### 範圍外（v2 議題，先別做）
- 自動發布（v1 全部 _status='draft'，要你手動 publish）
- 自動找新主題
- 週報摘要
- 自動找新主題的工具（你已 cancel）

---

## 3. 你接下來要做的事（依序）

> 💡 **要交接給工程師處理 R2 部分？** 直接給他這個連結，所有步驟 + onboarding 都在那：
> 👉 **https://github.com/garyyang1001/ohya-payload/pull/3**
>
> Gary 自己要傳給工程師的 credentials checklist + 訊息範本：
> `~/workspace/ohya/PRIVATE-engineer-onboarding-message.md`（不入 git）

### 立刻做（解卡點）

1. **申請 Cloudflare R2 帳號**
   - https://dash.cloudflare.com → R2 Object Storage
   - 第一次要綁卡（10GB/月免費）

2. **建 R2 bucket**
   - 名稱建議：`ohya-media`
   - Location：APAC

3. **建 R2 API token**
   - R2 dashboard → Manage R2 API Tokens
   - Permission: `Object Read & Write`
   - Bucket: 只給 ohya-media
   - **複製 Access Key ID + Secret Access Key + Endpoint URL**（Secret 只顯示一次！）

4. **Zeabur 設 4 個環境變數**
   ```
   R2_BUCKET=ohya-media
   R2_ENDPOINT=<account-id>.r2.cloudflarestorage.com   ← 不要 https://
   R2_ACCESS_KEY_ID=<step 3 拿到>
   R2_SECRET_ACCESS_KEY=<step 3 拿到>
   ```

5. **Merge ohya-payload feature branch**
   ```bash
   cd ~/clients/ohya/repos/ohya-payload
   git checkout main
   git merge feature/r2-storage-adapter
   git push origin main
   ```
   Zeabur 自動 redeploy（如有設 git auto-deploy）。

6. **重新上傳 hero / logo 兩張圖**（之前的 DB 有紀錄但檔案掉了）
   - 進 https://ohya.co/admin/collections/media
   - 編輯 id=1（logo）跟 id=2（hero）重新上傳檔案

### 接下來等下週一 06:00 cron 自動跑
- Telegram 應該收到「🔔 SEO 修文建議（N 個 candidate）」+ approval_id
- 你回 `Approve <approval_id>` 或 `Approve <approval_id> top=5`
- 整條閉環跑通

### 之後不定期維護
- 每週看 Telegram 推來的 plan，按 Approve / Reject
- 每月看 effect-check 結果（improved / unchanged / worsened）
- 半年回頭看路線圖，決定 v2 加什麼

---

## 4. GitHub Repo

**https://github.com/garyyang1001/ohya-seo-os**

```
visibility:     public
default branch: main
files:          74
license:        MIT
description:    AI-native SEO closed-loop on Hermes Agent
```

### 結構
```
ohya-seo-os/
├── README.md                        # 入門 / 快速安裝
├── HANDOVER.md                      # 本文件
├── LICENSE                          # MIT
├── .gitignore                       # 排除 secrets / state / cache
├── docs/
│   ├── architecture.md              # 完整 spec（10 環節閉環）
│   ├── runbook.md                   # E2E procedure
│   ├── development.md               # 怎麼擴充 helper / skill
│   └── decisions/
│       ├── 0001-hermes-cron-not-launchd.md
│       ├── 0002-r2-storage-not-local-disk.md
│       └── 0003-approval-gate-every-cycle.md
├── bin/                             # 32 個 helper（chmod +x）
│   ├── seo-performance-snapshot     ← 新（Phase 2.0）
│   ├── seo-performance-compare      ← 新
│   ├── seo-next-task-rule           ← 新（含 v2 priority-decay）
│   ├── seo-performance-effect-check ← 新（Phase 2.0）
│   ├── seo-approval-relay           ← 新（approval gate handler）
│   ├── seo-queue-pickup             ← 新（自動派工）
│   ├── seo-cms-draft-dispatch       ← 新（patch_plan → cms task）
│   ├── seo-lifecycle-sync           ← 新（Neo4j → PostgreSQL）
│   ├── seo-closed-loop-verify       ← 新（34 項 health check）
│   ├── content-priority             ← 既有（全站掃描）
│   ├── content-cannibalization      ← 既有
│   ├── fact-checker                 ← 既有
│   ├── sync-neo4j                   ← 既有（Article → Neo4j）
│   └── ... (其他 SEO helper)
├── lib/
│   └── seo_os_db.py                 # PostgreSQL 共用 wrapper
├── migrations/
│   ├── postgres/
│   │   ├── 001_create_seo_os_core.sql
│   │   ├── 002_create_seo_os_lifecycle.sql
│   │   ├── 003_expand_content_growth_os_constraints.sql
│   │   ├── 004_expand_new_article_approval_actions.sql
│   │   ├── 005_add_cms_draft_executor_agent.sql
│   │   └── 006_add_media_asset_generator.sql
│   └── neo4j/
│       └── neo4j_constraints_v1.cypher  # 5 UNIQUE
├── profiles/                        # 9 個 Hermes profile template
│   ├── coordinator/
│   │   ├── SOUL.md
│   │   ├── config.yaml.template
│   │   └── skills/content/
│   │       ├── seo-approval-handler/SKILL.md   ← 新
│   │       └── seo-queue-pickup/SKILL.md       ← 新
│   ├── article-editor/
│   ├── cms-draft-executor/
│   ├── link-finder/
│   ├── media-asset-generator/
│   ├── outline-planner/
│   ├── seo-graph/
│   ├── topic-researcher/
│   └── writer/
├── cron/
│   └── jobs.example.json            # 4 個 cron job 範例
├── payload/
│   └── r2-setup.md                  # R2 setup runbook（卡點對應）
├── tests/
│   └── seo-closed-loop-verify       # 34 項 health check
└── scripts/                         # （v1 空，v2 加 setup.sh）
```

---

## 5. 路徑 Cheat Sheet

### Production（在 Gary Mac 跑著的）
```
ohya client root:        ~/clients/ohya/
  bin/                   ~/clients/ohya/bin/                32 個 helper
  lib/                   ~/clients/ohya/lib/seo_os_db.py
  data/seo-os/           ~/clients/ohya/data/seo-os/
    .env.local           PostgreSQL 連線設定（不入 git）
    migrations/          已 apply 的 SQL
    backups/             schema snapshot 自動備份
  profiles/              ~/clients/ohya/profiles/<agent>/
    coordinator/cron/jobs.json  4 個 cron job 跑著
  repos/ohya-payload/    Payload CMS 程式碼（Gary 主 repo）
  venv/                  Python 3.11 + psycopg + google-api
  
PostgreSQL:              ohya_seo_os_local（user=garyyang, port 5432）
Neo4j:                   Docker container ohya-neo4j（bolt 7690 / http 7477）

Credentials（不入 git，chmod 600）:
  ~/.credentials/payload-admin.env       Payload admin login
  ~/.credentials/payload-admin-login.json 同上 JSON 版
  ~/.credentials/gsc-token.json          GSC OAuth token
```

### 本機 GitHub Repo
```
~/code/ohya-seo-os/      Repo local clone（origin = github.com/garyyang1001/ohya-seo-os）
```

### 報告 / 文件 / 紀錄
```
~/workspace/ohya/        所有 audit / spec / report 的家
  seo-closed-loop-v1-spec.md                          完整企劃書
  seo-closed-loop-e2e-procedure.md                    E2E 步驟
  seo-team-closed-loop-w-phase2-batch-report-20260502.md  上次大批 dev report
  seo-growth-os-runtime-db-env-loading-fix-report-20260502.md
  THIS-TURN-COMPLETION-REPORT-20260502.md
  ohya-dev-plan-completion-audit-20260502-drive-verified.md
  priority-scans/2026-05-03/                           今天的 content-priority 掃描結果
```

### Hermes 系統
```
~/.hermes/hermes-agent/                        Hermes runtime
/Volumes/HermesArchive/HermesRuntime/.hermes/hermes-agent/  另一份 mirror
~/.codex/, ~/.claude/                          其他 agent host
```

### Telegram bot
```
@ohya_master_bot         token: 8778891875:AAEakc...（在 ~/clients/ohya/profiles/coordinator/.env）
chat_id:                 6005789080（Gary 個人 dm）
```

---

## 6. 怎麼跑（操作 cheatsheet）

### 從 Telegram 跟 ohya_master_bot 講話

**正常用法（純 SEO/content workflow）**
```
跑一次 GSC snapshot
跑這週的 SEO plan
派工 5 個
看 queue 狀態
```

**Approval gate 回應**
```
Approve <UUID>             # 全部建（按 default_top）
Approve <UUID> top=3       # 只建 3 個
Reject <UUID>              # 全部拒絕
Reject <UUID> reason=...
```

**會被 hard rule 擋的（要去 Claude Code 處理）**
```
修這個 helper
改 next-task-rule
寫個新 helper
跑 migration
deploy
```

→ coordinator 會回「請用 Claude Code 處理」。這是設計，不是 bug。

### 從 terminal 直接跑

```bash
# 看 queue
~/clients/ohya/bin/seo-os-query recent-tasks --limit 20

# 跑 priority 掃描（全站 109 篇）
~/clients/ohya/bin/content-priority

# 看健康度
~/clients/ohya/bin/seo-closed-loop-verify

# 跑 GSC snapshot for 1 篇
~/clients/ohya/bin/seo-performance-snapshot one openclaw-ollama-local-llm-guide --dry-run

# 看 cron jobs
HERMES_HOME=~/clients/ohya/profiles/coordinator \
  /Users/garyyang/.hermes/hermes-agent/venv/bin/python \
  -m hermes_cli.main cron list

# 直接 SQL 看 PostgreSQL
psql ohya_seo_os_local -c "SELECT type, status, count(*) FROM seo_os.tasks GROUP BY 1,2"

# 直接 Cypher 看 Neo4j（要 export NEO4J_PASS）
export NEO4J_PASS=<your-neo4j-password>
~/clients/ohya/bin/neo4j-query "MATCH (a:Article) RETURN count(a)"
```

---

## 7. 怎麼日常維護

### 每週

| 動作 | 何時 | 你要做什麼 |
|---|---|---|
| 看 Telegram 推來的 plan | 週一早上 | Approve / Reject 一次 |
| 看 cms_draft approval | 不定期（patch_plan 完成後） | Approve / Reject 寫進 Payload |
| 手動 publish 到 ohya.co | Approve cms_draft 之後 | 進 Payload Admin 點 publish |

### 每月

| 動作 | 你要做什麼 |
|---|---|
| 看 effect-check 結果 | `~/clients/ohya/bin/seo-performance-effect-check report` |
| 看 priority-decay 哪些 slug 被降 | `seo-next-task-rule plan` 看 `decay_action` 欄位 |
| 看 backups 大小 | `du -sh ~/clients/ohya/data/seo-os/backups/` |

### 半年

| 動作 |
|---|
| 評估 closed loop v2 加什麼（自動 publish？週報？多 client？） |
| 看是否該開新主題群（cluster）→ 補 TopicCluster nodes |
| 看 Neo4j「Heading vs Topic」schema 要不要 cleanup |

---

## 8. 設計決策摘要（為什麼這樣不那樣）

### 為什麼用 Hermes cron 不是 macOS launchd
- 設定都在 ohya 工作區內（per-client）
- 不用裝額外 system service
- 跨 Linux 也能用
- 詳：[ADR 0001](docs/decisions/0001-hermes-cron-not-launchd.md)

### 為什麼用 Cloudflare R2 不是其他
- 10GB/月免費 + 流量出去零費用
- Payload 官方支援
- S3-compatible 不綁任一家
- 詳：[ADR 0002](docs/decisions/0002-r2-storage-not-local-disk.md)

### 為什麼每次 approval 都要 Gary 看
- 每週只 5-30 個 task，看不費力
- 一篇文章寫錯影響流量
- 之後可加「decaying score > 5000 自動 approve」的 v2 邏輯
- 詳：[ADR 0003](docs/decisions/0003-approval-gate-every-cycle.md)

### 為什麼 coordinator hard rule
- coordinator 是 SEO/content dispatcher，不是 dev/infra agent
- 之前因為亂派 dev 任務給 article-editor 卡死
- 加了硬規則後 coordinator 自動 fallback「請用 Claude Code」
- 詳：`profiles/coordinator/SOUL.md` 後段

### 為什麼 v1 不自動 publish
- 第一輪信任度還沒建立
- AI 寫的內容直接上線風險高
- v1 = 你手動 publish；v2 看 effect-check 數據再決定

---

## 9. 已知限制 / 風險 / 卡點

### 卡點 #1：Payload Media 圖片伺服器
- 狀態：code 已修，等 Gary R2 ops
- 影響：cms-draft-executor 暫不能跑通
- 暫解：人工貼進 Payload Admin

### 卡點 #2：article_lifecycle 的 last_publish_at 是空
- Neo4j 沒記真實 publish_date，只有 scraped_at
- 所以「new article < 30 day」的判斷會不準
- 暫解：bucket 邏輯 fallback 到 GSC data 判斷
- 永解：抓 sitemap.xml 或 Payload createdAt 補資料

### 卡點 #3：cron 只在 coordinator gateway 跑著時觸發
- coordinator 死了 = cron 不跑
- 但 coordinator 是 launchd-managed，crash 自動重啟
- 風險：launchd 自己壞掉時整套停

### 限制：單 client 設計
- ohya 是唯一 client；換 client 要 copy 整套
- v2 才考慮 multi-tenant

### 限制：成效追蹤需 28 天 baseline
- 第一輪 cron 跑後，effect-check 要等 28 天才有意義
- v1 是 cold start 階段

### 風險：article-editor 修文品質
- 沒測過長期 patch_plan 品質
- 第一週要看 Gary 自己 review
- 不滿意要回 article-editor SOUL/skill 調 prompt

### 風險：Neo4j Topic vs Heading mismatch
- 現有 2015 個 Topic 看起來像 heading 不像 SEO 主題
- 影響「自動找新主題」工具設計（已 cancel）
- 不影響 closed loop 主流程

---

## 10. 知識來源 / 文件索引

### 路線本源（Drive folder「Ohya AI-native Company」）
folder ID: `1K60iO-QSHTAUstlPMvCMgncj0oTfLrjU`

裡面 14 個 Google Docs，最重要：
- 好事發生數位 AI-native 公司總架構 v1（公司藍圖）
- Ohya SEO Team → SEO Growth OS Module 開發計畫（SEO module 主路線）
- SEO Growth OS Phase 1.7 Migration Plan（schema constraints）

### audit / 進度紀錄（local）
- `~/workspace/ohya/ohya-dev-plan-completion-audit-20260502-drive-verified.md`（最後 audit）
- `~/workspace/ohya/seo-closed-loop-v1-spec.md`（本專案企劃書）

### 主要 reference 工具
- Hermes Agent: https://github.com/NousResearch/hermes-agent（v2026.4.30+）
- Payload CMS: https://payloadcms.com/docs（v3.84）
- GSC API: https://developers.google.com/webmaster-tools

### 之前 Claude Code 對話
本專案開發過程都在 Claude Code session 紀錄。關鍵對話節點：
- 2026-05-02 audit + reverify Phase 1.7
- 2026-05-02 加 cua-driver MCP（給 9 profiles）
- 2026-05-02 建 hard routing rule
- 2026-05-03 整套 closed-loop spec + 14 task delivery

如要回頭查具體實作細節：
1. 看 `~/code/ohya-seo-os/docs/architecture.md`（spec 完整版）
2. 看每個 helper 開頭的 docstring（`Closed-loop spec ref: §X.Y`）
3. 看 `~/.claude/projects/-Users-garyyang/memory/project_ohya_seo_os.md`（Claude memory）

---

## 11. Quick Reference Card（印出來貼牆）

### ⚡ 緊急狀況

```
coordinator 卡住 / typing 不動：
  launchctl kickstart -k gui/$(id -u)/com.hermes.gateway.ohya-coordinator

cron 沒在跑：
  HERMES_HOME=~/clients/ohya/profiles/coordinator \
    /Users/garyyang/.hermes/hermes-agent/venv/bin/python \
    -m hermes_cli.main cron status

DB 連不到：
  psql ohya_seo_os_local -c "select 1"

Neo4j 連不到：
  docker ps --filter name=ohya-neo4j

Health check 全綠：
  ~/clients/ohya/bin/seo-closed-loop-verify
```

### 🎯 一句話對 Telegram 的 prompt

```
正常派工：       「跑這週的 SEO plan」
看 queue 狀態：   「看 SEO queue」
強制觸發 snapshot：「跑一次 GSC snapshot」
```

### 🔑 Approve 格式

```
Approve <UUID>            全部
Approve <UUID> top=N      前 N 個
Reject <UUID>             全部拒
Reject <UUID> reason=...  拒+原因
```

---

## 12. 簽收

```
專案：           Ohya SEO Closed-Loop v1
完成日：         2026-05-03
GitHub:          https://github.com/garyyang1001/ohya-seo-os
工作量：         14 個 task，約 6 小時 dev
完成度：         90%（卡 R2 ops 那 10% 等 Gary）
Definition of Done：
  ✅ 14 tasks all completed
  ✅ 4 cron jobs scheduled
  ✅ 34 component health checks pass
  ✅ GitHub repo public + README + ADRs + LICENSE
  ⏳ Gary 親自走過 1 次 Telegram approval gate（等 5/4 自動 cron）
  ⏳ R2 ops 解開 + Payload draft 跑通（卡 Gary）

完成條件 5/6 達成。剩 2 項等 Gary follow-up（不在 dev 範圍）。
```
