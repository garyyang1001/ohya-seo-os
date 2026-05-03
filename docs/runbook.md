# SEO Closed-Loop E2E Procedure（給 Gary 從 Telegram 跑一次完整閉環）

Closed-loop spec ref: §11 + §12

## 前提

Component health 已過（`seo-closed-loop-verify` 34/34 ✅）。
Gary R2 ops（Task #9 docs/r2-storage-setup.md）已操作完成才能跑到最後一哩。

## 角色分工

```
Claude Code 已 deliver：所有 helper、skill、cron job、spec、code
Gary 要做：
  1. R2 ops（解開 Payload Media 卡點）
  2. 從 Telegram 主動觸發或等 cron 自動跑
  3. 在 Telegram 按 Approve / Reject
```

## E2E 步驟

### Step 1：等或主動觸發 GSC snapshot
- 自動：每天 04:00 cron `ohya-gsc-daily-snapshot` 跑
- 手動：Telegram 講「跑一次 GSC snapshot」coordinator 會 invoke helper

驗證：
```bash
psql -U garyyang -d ohya_seo_os_local \
  -c "SELECT count(*) FROM seo_os.performance_snapshots WHERE snapshot_date = current_date"
# 應 >= 100
```

### Step 2：等或主動觸發 weekly next_task plan
- 自動：每週一 06:00 cron `ohya-weekly-next-task-plan` 跑
- 手動：Telegram 講「跑這週的 SEO plan」

預期：Telegram 收到 markdown 預覽 + approval_id。

### Step 3：Gary 在 Telegram 回 approve
```
Approve <approval_id>          # 全部建（按 default_top）
Approve <approval_id> top=3    # 只建 3 個
Reject <approval_id>           # 全部拒絕
```

`seo-approval-handler` skill 會自動 invoke helper：
- approve → 跑 `seo-next-task-rule create --top N` → INSERT seo_os.tasks status=pending

### Step 4：等 queue-pickup 自動派工
- 沒設專門 cron（v1 範圍）— 可手動跑
- 手動：Telegram 講「派工」或「dispatch」coordinator 會 invoke `seo-queue-pickup dispatch --limit 5`

子 agent（article-editor / link-finder）spawn 跑 → 產 audit/patch artifact → 標 task done。

驗證：
```bash
~/clients/ohya/bin/seo-os-query recent-tasks --limit 10
# 看到剛建的 task status=running 或 done
```

### Step 5：等 cms-draft-dispatch 偵測 patch_plan
- 自動：每小時 cron `ohya-cms-draft-dispatch` 跑
- 找到 `refresh/audit done + patch_plan artifact + 沒對應 cms_draft 子 task` 的 → 建 cms_draft awaiting_approval + approval gate

預期：Telegram 收到「📝 patch_plan 完成，要不要寫進 Payload draft？」

### Step 6：Gary 在 Telegram approve cms_draft
```
Approve <cms_approval_id>
```

→ cms_draft task 從 awaiting_approval 變 pending → 下次 queue-pickup 派 cms-draft-executor

### Step 7：cms-draft-executor 寫 Payload draft
**前提**：Gary 已完成 R2 ops（Task #9）+ Payload redeploy。

- 用 ~/.credentials/payload-admin.env login Payload
- 把 patch_plan 內容寫進 Payload post（_status='draft' only）
- 回傳 admin URL + preview URL

### Step 8：人工檢查 preview
Gary 在 Telegram 收到 preview URL → 開 browser 看內容對不對。
有問題就 Telegram 講「拒絕這個 draft / 重做」。
OK 就在 Payload Admin 手動點 publish（v1 範圍：publish 不自動）。

### Step 9：N=28 天後 effect-check
- 自動：每天 04:30 cron `ohya-performance-effect-check` 跑
- 對 task done ≥ 28 天前的 slug 重抓 GSC
- 比對 baseline → 標 improved / unchanged / worsened
- 寫 workflow_event type=performance_checked

### Step 10：下次 plan 套用 priority-decay
- 下週一的 next_task plan 會看 effect history
- 修了沒效（worsened/unchanged）的 slug 自動降 priority 或改派 cannibalization scan
- 形成 v1 完整閉環

## E2E 通過標準

```
Step 1-2 跑通，Telegram 看到 approval gate          ✅ closed loop 前段
Step 3 approve → tasks INSERT 進 queue              ✅ approval gate 工作
Step 4-5 子 agent 跑完，produce artifact            ✅ 員工執行
Step 6 cms approval gate                            ✅ production gate
Step 7 cms-draft-executor 真寫 Payload              ✅ 寫回網站（卡 R2 ops）
Step 8 preview 看得到                               ✅ 人工驗證
Step 9-10 effect-check + decay                      ⏳ 等 28 天後驗證
```

## v1 還沒做的（未來）

- 自動 publish（v1 全部都要 Gary 點 Payload Admin 手動 publish）
- weekly 週報（spec §4 列了但這次沒建）
- 自動找新主題（Gary 已決定 cancel）

## 卡 Gary 的 ops（不在 v1 自動化範圍）

- R2 帳號 / bucket / API token / Zeabur env vars
- Payload redeploy
- 第一次 cms-draft-executor 真寫 Payload draft 後，需 Gary 親自確認 preview

完成這幾項，Closed-loop v1 = 100% 跑通。
