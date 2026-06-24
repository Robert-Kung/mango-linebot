## 1. 專案骨架 + 對外通道先行（webhook 可實測）

- [ ] 1.1 建立 Python 專案結構：`domain/`、`services/`、`adapters/{line,sheets,db,llm}/`、`config/`、`tests/`
- [ ] 1.2 加入依賴（fastapi、uvicorn、line-bot-sdk、gspread、google-auth、pydantic、pytest；anthropic 留 Phase 2）
- [ ] 1.3 載入設定：商品目錄 + 運費表（YAML）、`.env`（pydantic settings）
- [ ] 1.4 商品/運費設定檔：10 SKU + fee_by_boxes（1:150,2:250,**3/4/5+ 待賣家給數字後寫入**）+ 箱數合併規則 + fee_fallback
- [ ] 1.5 **確認 Cloudflare 對外網域**；docker-compose 起 cloudflared，對映 hostname → app
- [ ] 1.6 FastAPI app + `/webhook`（先回 200 stub）+ `/health`，於 LINE 後台設 webhook URL 做連通實測

## 2. Domain（純邏輯，先寫測試）

- [ ] 2.1 SKU/商品目錄 model + 載入與查詢
- [ ] 2.2 運費試算：依同址箱數查表（1/2/3+），超出上限回 fallback（單元測試涵蓋 1/2/3/超限）
- [ ] 2.3 訂單 model + 總額計算（明細小計 + 運費）
- [ ] 2.4 訂單狀態機：合法/非法流轉（單元測試）

## 3. 持久化（DB adapter）

- [ ] 3.1 Repository interface（orders、conversation_sessions）
- [ ] 3.2 SQLite 實作 + schema/migration（orders 含 `shipped_notified_at`、對帳欄）
- [ ] 3.3 訂單編號 `order_id` 產生器（可讀、唯一）— 對帳與同步的主鍵，優先實作

## 4. LINE 接入

- [ ] 4.1 `/webhook` 簽章驗證、即時回 200、事件分派（測試含偽造簽章回 400）
- [ ] 4.2 LINE adapter：reply / push、Quick Reply、Flex 訊息封裝

## 5. 下單對話（模板為主）

- [ ] 5.1 對話狀態機：選規格→粒數級→數量→加購→收件資訊→確認
- [ ] 5.2 草稿 session 存取 + 一次性 confirm token + 逾時清除
- [ ] 5.3 訂單確認卡（Flex）：明細+運費+總額；確認/修改/取消
- [ ] 5.4 確認成立（原子消費 token）：寫 DB、狀態 pending_payment、回付款指示（帳號未設顯示「請洽客服」）
- [ ] 5.5 防重複成單測試：重複點擊 / LINE 逾時重送同 postback 只成立一筆

## 6. Google Sheets 同步（欄位級擁有權）

- [ ] 6.1 Sheets adapter（Service Account 認證、欄位對映、`order_id` 為鎖定鍵欄）
- [ ] 6.2 訂單成立 → 背景 **append** 新列 + 失敗重試（只寫系統欄，不整列重寫）
- [ ] 6.3 poll 試算表「狀態/物流單號」變更 → 依 order_id 回寫 DB（永不覆寫團隊欄）
- [ ] 6.4 狀態欄資料驗證下拉值文件化 + 無效值/列位移動依 order_id 容錯（測試涵蓋排序/插列）

## 7. 轉帳回報與出貨通知（idempotent）

- [ ] 7.1 轉帳回報：以 order_id 綁定 + 金額 sanity check（不符標記待確認）→ paid_reported（測試：帶編號/未帶多筆/金額不符/查無）
- [ ] 7.2 已對帳（試算表）→ 依 order_id 回寫 DB paid
- [ ] 7.3 出貨通知 idempotency：poll「已出貨」且 `shipped_notified_at` 為空才 push，**push 成功後才寫標記**（測試：首送/失敗補送/不重送）

## 8. 消費者自助

- [ ] 8.1 查自己的訂單與狀態（僅本人）
- [ ] 8.2 取消 pending_payment 訂單；拒絕取消 shipped
- [ ] 8.3 看價目表

## 9. 部署收尾

- [ ] 9.1 Dockerfile + docker-compose 完整化（app + cloudflared）、金鑰唯讀掛載、SQLite volume
- [ ] 9.2 部署文件：建 LINE Channel（重設）、Cloudflare Tunnel、共用試算表給 SA、設 webhook URL
- [ ] 9.3 .gitignore 核對（金鑰/.env/DB 未進版控）

## 10. 驗收

- [ ] 10.1 golden path 走完：下單→確認→付款提醒→回報(order_id)→出貨通知（只收到一次）
- [ ] 10.2 真人同事試單一輪，修正問題
- [ ] 10.3 個資與機密檢查（查詢限本人、金鑰未進版控）

## 11. Phase 2（MVP 後，不阻擋上線）

- [ ] 11.1 LLM 自由文字 fallback：查 `/claude-api` 確認 model id → 解析草稿（失敗退模板）→ 一律進確認卡、不直接成單
- [ ] 11.2 視 poll 表現決定是否改 Apps Script `onEdit` webhook 推送
