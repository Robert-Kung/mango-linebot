## Why

家人要賣芒果，原本用 Google 表單開團購只能單向收單，無法互動、無法即時試算運費、無法回報轉帳、出貨進度與對帳散落各處需人工轉謄。芒果是季節性、批次出貨的生鮮，需要一個能即時對話下單、自動入帳、團隊可共編出貨並自動通知消費者的閉環工具。本季同事/親友團購即為驗證場景。

## What Changes

- 新增 LINE Messaging API webhook，接收並回應消費者訊息（驗證 `X-Line-Signature`）。
- 新增**混合下單對話**：模板/Quick Reply 為主引導選購（2 規格 × 5 粒數級 = 10 SKU），自由文字交給 LLM 解析成草稿；訂單成立前一律經「確認卡」按鈕。
- 新增**運費試算**：依同址總箱數查表（1箱150 / 2箱250 / 3箱+保留可設定，未設定 fallback「請洽客服」）；僅宅配。
- 新增**訂單持久化**：確認後寫入 DB（真相來源），背景同步至 Google 試算表供團隊共編。
- 新增**轉帳回報**半自動對帳：消費者回報末五碼+金額 → 標記待對帳。
- 新增**出貨通知**：團隊在試算表改狀態「已出貨」+物流單號 → 系統 poll 偵測 → LINE 推播通知消費者。
- 新增消費者自助：查自己訂單、取消未付款訂單、看價目表。

## Capabilities

### New Capabilities
- `line-messaging`: LINE webhook 接收/回覆、簽章驗證、Quick Reply/Flex 訊息、主動推播。
- `order-conversation`: 下單對話狀態機、草稿管理、確認卡、自由文字 LLM fallback 解析。
- `product-pricing`: 商品/價格設定（10 SKU）與依箱數的運費試算規則。
- `order-management`: 訂單資料模型、狀態流轉（draft→pending_payment→paid_reported→paid→shipped→done/cancelled）、查詢與取消。
- `sheets-sync`: DB↔Google 試算表雙向（成立寫入、出貨/對帳 poll 回讀並觸發推播）。
- `payment-reporting`: 轉帳回報蒐集（末五碼+金額）與待對帳標記。

### Modified Capabilities
<!-- 無既有 spec，全為新建。 -->

## Impact

- 新專案，無既有程式衝擊。技術棧：Python + FastAPI、`line-bot-sdk`、SQLite（預留 Postgres）、`gspread`、Claude（LLM fallback，可關閉）。
- 部署：Docker Compose（app + cloudflared）；對外經 Cloudflare Tunnel，免開 443/免固定 IP。
- 外部依賴與機密：LINE Channel secret/token、Google Service Account 金鑰、Cloudflare Tunnel token、（後補）匯款帳號、（可選）Anthropic API key — 全放 `.env`，不進版控。
- 個資：蒐集收件人姓名/電話/地址，最小蒐集、HTTPS 傳輸、存取限縮。
