---
name: seo-queue-pickup
description: >
  SEO closed-loop 自動派工 skill。掃 seo_os.tasks 中 status=pending 的任務，
  自動派工給對應 agent。可由 cron job 定時觸發，或 Gary 手動觸發。
  觸發關鍵字：派工、queue pickup、自動派、seo_os.tasks pending、coordinator dispatch、
  pickup task。
version: 1.0.0
author: Claude Code
metadata:
  hermes:
    tags: [seo, closed-loop, dispatch, ohya]
    category: content
---

# SEO Closed-Loop Queue Pickup

ohya coordinator 的自動派工 skill。**只負責**從 `seo_os.tasks` 拿 pending task 派出去，不負責產生新 task（那是 next-task-rule + approval-relay 的事）。

## 觸發

1. 自動：cron job「ohya-seo-queue-pickup」每 30 分跑一次
2. 手動：Gary 在 Telegram 講「派工」「pickup」「dispatch」「派 5 個」之類

## 動作

```bash
# 1. 看現在 pending 多少
/Users/garyyang/clients/ohya/bin/seo-queue-pickup list

# 2. 派前 5 個（按 priority + age 排序）
/Users/garyyang/clients/ohya/bin/seo-queue-pickup dispatch --limit 5

# 3. 看單一 task 跑到哪
/Users/garyyang/clients/ohya/bin/seo-queue-pickup status <task_id>
```

helper 內部會：
- atomic UPDATE pending → running（避免 race）
- 寫 workflow_event agent_dispatched
- subprocess spawn 對應 agent (article-editor / link-finder / cms-draft-executor)
- 子 agent 跑完自己標 task done + 寫 artifact

## 預設派工數

- cron 觸發：`--limit 5`（避免一次淹爆 article-editor）
- Gary 手動：照 Gary 講的數量；沒講就 `--limit 5`

## 邊界

- 你**只**呼叫 `seo-queue-pickup` helper
- 不直接 spawn 子 agent（helper 處理）
- 不重複派工（helper 用 atomic UPDATE 保護）
- 派完後在 Telegram 簡短回 Gary：「派出 N 個 task：[task_id list]」

## 不在你職責範圍

- 看 article-editor 結果好不好（agent 自己寫 artifact，Gary 自己看）
- 改 task 內容（task 是 next-task-rule 產的，不是你改）
- 把 patch_plan 寫回 Payload（那是 cms-draft-executor 的事）

## 與其他 closed-loop 元件的關係

- 上游：`seo-approval-handler` skill 已 INSERT pending tasks 進 queue
- 你（本 skill）：每 30 分自動 pickup → 派工
- 下游：article-editor / link-finder 接 task，跑完寫 artifact

## Closed-loop spec ref: §3.2 + §7
