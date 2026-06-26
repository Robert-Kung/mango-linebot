## ADDED Requirements

### Requirement: Sheets API 配額防護
系統 SHALL 控制試算表讀寫頻率以避免逼近 Google Sheets API 配額：衍生分頁（揀貨表/待出貨清單）MUST 僅在內容相對上一輪有變動時才重寫；設定分頁讀取 MUST 與訂單 poll 解耦並降頻（建議 5 分鐘）；同一輪的多格寫入 SHOULD 以 `batch_update` 合併。

#### Scenario: 無變動不重寫衍生分頁
- **WHEN** 一輪 poll 後待出貨彙總內容與上一輪相同
- **THEN** 系統略過該分頁重寫，不發出多餘寫入請求

#### Scenario: 設定降頻讀取
- **WHEN** 訂單 poll 每 60 秒執行
- **THEN** 設定分頁不必每輪讀取，依較低頻率（如每 5 分鐘）讀取一次
