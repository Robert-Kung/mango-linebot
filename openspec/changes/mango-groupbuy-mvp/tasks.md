## 1. 專案骨架與設定

- [ ] 1.1 建立 Python 專案結構：`domain/`、`services/`、`adapters/{line,sheets,db,llm}/`、`config/`、`tests/`
- [ ] 1.2 加入依賴（fastapi、uvicorn、line-bot-sdk、gspread、google-auth、pydantic、anthropic、pytest）
- [ ] 1.3 載入設定：商品目錄 + 運費表（YAML）、`.env`（pydantic settings）
- [ ] 1.4 商品/運費設定檔填入 10 SKU 與 fee_by_boxes（1:150,2:250）+ fee_fallback

## 2. Domain（純邏輯，先寫測試）

- [ ] 2.1 SKU/商品目錄 model + 載入與查詢
- [ ] 2.2 運費試算：依同址箱數查表，未設定箱數回 fallback（單元測試涵蓋 1/2/3 箱）
- [ ] 2.3 訂單 model + 總額計算（明細小計 + 運費）
- [ ] 2.4 訂單狀態機：合法/非法流轉（單元測試）

## 3. 持久化（DB adapter）

- [ ] 3.1 Repository interface（orders、conversation_sessions）
- [ ] 3.2 SQLite 實作 + schema/migration
- [ ] 3.3 訂單編號產生器（可讀、唯一）

## 4. LINE 接入

- [ ] 4.1 FastAPI `/webhook`：簽章驗證、即時回 200、事件分派（測試含偽造簽章回 400）
- [ ] 4.2 LINE adapter：reply / push、Quick Reply、Flex 訊息封裝
- [ ] 4.3 健康檢查端點

## 5. 下單對話（模板為主）

- [ ] 5.1 對話狀態機：選規格→粒數級→數量→加購→收件資訊→確認
- [ ] 5.2 草稿 session 存取與逾時清除
- [ ] 5.3 訂單確認卡（Flex）：明細+運費+總額；確認/修改/取消
- [ ] 5.4 確認成立：寫 DB、狀態 pending_payment、回付款指示（帳號未設顯示「請洽客服」）
- [ ] 5.5 防重複成單

## 6. Google Sheets 同步

- [ ] 6.1 Sheets adapter（Service Account 認證、欄位對映）
- [ ] 6.2 訂單成立 → 背景寫入 + 失敗重試
- [ ] 6.3 poll 試算表「狀態/物流單號」變更 → 回寫 DB
- [ ] 6.4 狀態欄資料驗證下拉值文件化 + 無效值略過告警

## 7. 轉帳回報與出貨通知

- [ ] 7.1 轉帳回報流程：末五碼+金額 → 比對未付款訂單 → paid_reported（多筆需指定）
- [ ] 7.2 已對帳（試算表）→ DB paid
- [ ] 7.3 已出貨（試算表）→ DB shipped + push 出貨通知（含物流單號）

## 8. 消費者自助

- [ ] 8.1 查自己的訂單與狀態（僅本人）
- [ ] 8.2 取消 pending_payment 訂單；拒絕取消 shipped
- [ ] 8.3 看價目表

## 9. LLM fallback（混合互動；可於純模板上線後再做）

- [ ] 9.1 查 `/claude-api` 確認 model id 與用法
- [ ] 9.2 自由文字 → 結構化草稿解析（失敗退模板）
- [ ] 9.3 解析結果一律進確認卡；不直接成單（測試覆蓋）

## 10. 部署

- [ ] 10.1 Dockerfile + docker-compose（app + cloudflared）
- [ ] 10.2 cloudflared 帶 tunnel token、對映 hostname → app
- [ ] 10.3 金鑰唯讀掛載、SQLite volume、.gitignore 核對
- [ ] 10.4 部署文件：建 LINE Channel、建 Tunnel、共用試算表、設 webhook URL

## 11. 驗收

- [ ] 11.1 golden path 走完：下單→確認→付款提醒→回報→出貨通知
- [ ] 11.2 真人同事試單一輪，修正問題
- [ ] 11.3 個資與機密檢查（查詢限本人、金鑰未進版控）
