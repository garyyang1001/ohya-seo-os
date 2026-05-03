# Payload Media → Cloudflare R2 Storage Setup

Closed-loop spec ref: §6

## 為什麼

ohya-payload Media collection 之前用 `staticDir: 'media'` 寫進 container 本地 disk。Zeabur 部署沒掛 persistent volume，container 重啟檔案掉 → `/api/media/file/<x>` 回 HTTP 404。

修法：用 `@payloadcms/storage-s3` plugin 把 media 寫到 Cloudflare R2（S3-compatible）。

## 已完成（Claude Code）

- ✅ `pnpm add @payloadcms/storage-s3 @aws-sdk/client-s3`
- ✅ `src/payload.config.ts` 加上 R2 storage plugin（條件式：只有 4 個 R2 env var 都設時啟用）
- ✅ Branch: `feature/r2-storage-adapter`（local commit pending）

## Gary 要做的（ops，不能由 agent 代勞）

### Step 1：申請 Cloudflare R2 帳號（如果還沒）

1. 去 https://dash.cloudflare.com/ 註冊帳號（如果沒）
2. 左邊 sidebar → R2 Object Storage
3. 第一次會要綁信用卡（但有 10GB/月免費）

### Step 2：建 bucket

1. R2 dashboard → "Create bucket"
2. Bucket name：建議 `ohya-media`
3. Location：建議 APAC 或 Auto
4. Storage class：Standard

### Step 3：開 public access（讓 ohya.co 能直接讀檔）

1. 進 bucket → Settings → Public access
2. 啟用 "Allow Access"
3. 拿到 public URL（格式 `https://pub-xxxxxx.r2.dev/`）— **這個之後要設 PAYLOAD_PUBLIC_BLOB_URL（如果你想用 R2 直接 serve）**
   - 或者用 Cloudflare Workers 包一層 caching（進階，先 skip）

### Step 4：建 API Token

1. R2 dashboard → 右上 "Manage R2 API Tokens"
2. "Create API Token"
3. Permission: `Object Read & Write`
4. Specify bucket: `ohya-media` only
5. TTL: forever（或自訂）
6. Create → **複製顯示的：**
   - Access Key ID
   - Secret Access Key
   - Endpoint URL（格式 `https://<account-id>.r2.cloudflarestorage.com`）

⚠️ Secret Access Key **只會顯示一次**，存到密碼管理器。

### Step 5：Zeabur 設環境變數

1. Zeabur dashboard → ohya-payload service → Variables
2. 加 4 個（**R2_ENDPOINT 不含 https://**，只填 domain 部分）：

```
R2_BUCKET=ohya-media
R2_ENDPOINT=<account-id>.r2.cloudflarestorage.com
R2_ACCESS_KEY_ID=<從 Step 4 拿到>
R2_SECRET_ACCESS_KEY=<從 Step 4 拿到>
```

### Step 6：merge feature branch + redeploy

```bash
cd ~/clients/ohya/repos/ohya-payload

# 切回 main + merge
git checkout main
git merge feature/r2-storage-adapter

# push
git push origin main
```

Zeabur 會 auto-redeploy（如果有設 git auto-deploy）。或手動觸發。

### Step 7：驗證

部署完成後：

```bash
# 1. login 拿 JWT
JWT=$(curl -s -X POST "https://ohya.co/api/users/login" \
  -H "Content-Type: application/json" \
  -d '{"email":"YOUR_PAYLOAD_ADMIN_EMAIL","password":"<your-password>"}' \
  | python3 -c "import json,sys;print(json.load(sys.stdin)['token'])")

# 2. 上傳測試圖（任意小 PNG）
curl -X POST "https://ohya.co/api/media" \
  -H "Authorization: JWT $JWT" \
  -F "file=@/path/to/test.png" \
  -F 'alt=test r2 upload'

# 3. 取回那個 doc 的 url
curl -s "https://ohya.co/api/media?limit=1&depth=0&sort=-createdAt" \
  -H "Authorization: JWT $JWT" \
  | python3 -m json.tool

# 4. 確認 url 不是 404
curl -I "<url-from-step-3>"
```

預期：`HTTP/2 200` + `content-type: image/png`。

### Step 8：重新上傳之前掉的兩個檔案

之前 hero.png + logo.svg DB 紀錄存在但檔案 404，要重新上傳覆蓋：

選項 A — 刪 DB 紀錄重來：
```sql
DELETE FROM media WHERE id IN (1, 2);
```
然後從 cms-draft-executor 流程重新上傳兩個檔案到 Payload。

選項 B — 手動透過 Admin UI 重新上傳：
- 進 https://ohya.co/admin/collections/media
- 選那兩個 doc 編輯，上傳新檔案

選項 A 比較乾淨，由 Gary 決定。

## 安全旗標

```
production_db_write           : Step 8 才需要（刪 media DB 紀錄）
deploy                         : Step 6 由 Gary 親自觸發
secret_in_git                  : 永遠 false（R2 keys 只在 Zeabur env，不進 git）
zeabur_env_modified            : Step 5 由 Gary 親自設
```

## Rollback plan

如果 R2 啟用後出問題：

```bash
# 在 Zeabur 把 4 個 R2_* env var 全部刪掉
# Payload code 的 hasR2Config check 會 fall back 到 plugins=[]
# 等於回到原本 staticDir 行為（雖然 disable 後檔案還是會 404，但 Payload service 不會炸）
```

或更徹底：

```bash
# revert merge
git revert <merge-commit>
git push origin main
# Zeabur redeploy
```

## Closed-loop 銜接

R2 storage 啟用後：
- Phase 1.9 cms-draft-executor 上傳 hero/logo 真的會落 R2
- file URL 永遠 200（不會再因 container 重啟掉）
- 解開「貼文章回網站」這條閉環卡點
