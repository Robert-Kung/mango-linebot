# line-messaging Specification

## Purpose
TBD - created by archiving change mango-groupbuy-mvp. Update Purpose after archive.
## Requirements
### Requirement: Webhook 簽章驗證
系統 SHALL 對每個進入 `/webhook` 的請求驗證 LINE 的 `X-Line-Signature`，簽章不符 MUST 回 400 並忽略內容。

#### Scenario: 合法簽章
- **WHEN** 收到帶正確 `X-Line-Signature` 的 webhook 請求
- **THEN** 系統解析事件並交給對話處理流程

#### Scenario: 偽造簽章
- **WHEN** 收到簽章錯誤或缺失的請求
- **THEN** 系統回 400 且不處理任何事件、不回覆訊息

### Requirement: Webhook 快速回應
系統 SHALL 在收到 webhook 後即時回 200，較重的處理（DB、Sheets、LLM）不得阻塞回應導致 LINE 逾時重送。

#### Scenario: 正常事件
- **WHEN** webhook 帶一則文字訊息事件
- **THEN** 系統在處理上限時間內回 200，且訊息被處理

### Requirement: 回覆與推播訊息
系統 SHALL 能以 reply（回覆 token）回應使用者，並能對指定 user 發送 push 訊息；訊息支援 Quick Reply 與 Flex Message。

#### Scenario: Quick Reply 引導
- **WHEN** 使用者進入選購流程
- **THEN** 系統以含 Quick Reply 選項的訊息回覆

#### Scenario: 出貨主動推播
- **WHEN** 某訂單被標記已出貨
- **THEN** 系統對該訂單的 LINE user 發送 push 出貨通知

### Requirement: 含圖片的 Flex 訊息
系統 SHALL 支援帶圖片的 Flex 訊息（如商品圖 Carousel、含可複製欄位的卡片）。圖片來源 MUST 為公開 HTTPS 網址（由 app `/static` 自託管，避免第三方圖床對 LINE 不穩）。圖片載入失敗或缺漏時 MUST 有純文字退路。

#### Scenario: 商品圖卡片
- **WHEN** 系統需呈現帶商品圖的訊息且圖片可用
- **THEN** 系統送出 hero 圖指向 `/static` 公開網址的 Flex 卡

#### Scenario: 圖片缺漏退純文字
- **WHEN** 對應商品圖不存在
- **THEN** 系統改送純文字版本，不送出壞圖、不報錯

### Requirement: 靜態圖片服務
系統 SHALL 透過 app 的 `/static` 路由對外提供商品圖片（公開唯讀），供 Flex 訊息以 `PUBLIC_BASE_URL/static/...` 引用。

#### Scenario: 取得商品圖
- **WHEN** LINE 用戶端請求 Flex 卡引用的 `/static` 圖片網址
- **THEN** app 回應該圖片內容

