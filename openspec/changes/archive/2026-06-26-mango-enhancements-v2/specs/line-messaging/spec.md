## ADDED Requirements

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
