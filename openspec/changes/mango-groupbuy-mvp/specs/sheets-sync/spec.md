## ADDED Requirements

### Requirement: 訂單同步至試算表
系統 SHALL 在訂單成立後將其寫入 Google 試算表（背景任務，失敗重試並記錄）。DB MUST 為真相來源，試算表為同步鏡像。

#### Scenario: 成立後寫入
- **WHEN** 一筆訂單成立
- **THEN** 該訂單出現在試算表，欄位完整

#### Scenario: 寫入暫時失敗
- **WHEN** Sheets API 暫時失敗
- **THEN** 系統重試並記錄，DB 訂單不受影響

### Requirement: 出貨/對帳狀態回讀
系統 SHALL 定時 poll 試算表的「狀態」與「物流單號」欄位變更並回寫 DB。狀態欄 MUST 為固定值下拉以避免解析失敗。

#### Scenario: 標記已出貨觸發推播
- **WHEN** 團隊在試算表把某筆狀態改為「已出貨」並填物流單號
- **THEN** 系統回寫 DB（shipped + 物流單號）並對該消費者推播出貨通知

#### Scenario: 標記已對帳
- **WHEN** 團隊把某筆狀態改為「已對帳」
- **THEN** 系統回寫 DB 狀態為 paid

#### Scenario: 無效狀態值
- **WHEN** 試算表狀態欄出現非預期值
- **THEN** 系統略過該筆變更、記錄警告，不回寫錯誤狀態
