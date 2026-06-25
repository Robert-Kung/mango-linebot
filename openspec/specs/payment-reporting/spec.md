# payment-reporting Specification

## Purpose
TBD - created by archiving change mango-groupbuy-mvp. Update Purpose after archive.
## Requirements
### Requirement: 轉帳回報（以 order_id 為對帳鍵）
系統 SHALL 讓使用者回報轉帳資訊，以**訂單編號 `order_id`** 為主鍵綁定該筆訂單，金額作為 sanity check，末五碼僅作為人工對銀行帳的輔助記錄。回報後標記 paid_reported，並把末五碼/金額寫入試算表團隊欄供人工勾稽。MUST NOT 僅憑「末五碼+金額」自動對帳（小 N 下金額易撞號）。

#### Scenario: 帶訂單編號回報
- **WHEN** 使用者回報某 order_id 的轉帳（末五碼 + 金額）
- **THEN** 系統綁定該訂單；金額與訂單總額一致則標記 paid_reported 回覆「已收到，待對帳」

#### Scenario: 金額與訂單不符
- **WHEN** 回報金額與該 order_id 總額不符
- **THEN** 系統仍記錄回報但標記「金額待確認」提示人工查核，不靜默通過

#### Scenario: 未指定訂單且有多筆待付款
- **WHEN** 使用者回報轉帳未帶訂單編號且有多筆 pending_payment 訂單
- **THEN** 系統列出待付款訂單請使用者指定 order_id

#### Scenario: 找不到對應訂單
- **WHEN** 使用者回報轉帳但無待付款訂單
- **THEN** 系統提示查無待付款訂單並引導查詢

### Requirement: 付款資訊待補處理
系統 SHALL 在匯款帳號未設定時，於付款指示顯示「請洽客服」而非空白或錯誤；設定後即顯示完整帳號。

#### Scenario: 帳號未設定
- **WHEN** 訂單成立但設定檔未填匯款帳號
- **THEN** 付款指示顯示「請洽客服」並仍接受後續轉帳回報

