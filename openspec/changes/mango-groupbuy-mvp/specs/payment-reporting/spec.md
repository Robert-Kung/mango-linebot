## ADDED Requirements

### Requirement: 轉帳回報
系統 SHALL 讓使用者回報轉帳資訊（末五碼 + 金額），比對其未付款訂單後標記為 paid_reported，並把末五碼/金額寫入試算表供人工對帳。

#### Scenario: 單筆待付款
- **WHEN** 使用者回報末五碼與金額且只有一筆 pending_payment 訂單
- **THEN** 系統將該訂單標記 paid_reported 並回覆「已收到，待對帳」

#### Scenario: 多筆待付款需指定
- **WHEN** 使用者回報轉帳但有多筆 pending_payment 訂單
- **THEN** 系統請使用者指定訂單編號後再標記

#### Scenario: 找不到對應訂單
- **WHEN** 使用者回報轉帳但無待付款訂單
- **THEN** 系統提示查無待付款訂單並引導查詢

### Requirement: 付款資訊待補處理
系統 SHALL 在匯款帳號未設定時，於付款指示顯示「請洽客服」而非空白或錯誤；設定後即顯示完整帳號。

#### Scenario: 帳號未設定
- **WHEN** 訂單成立但設定檔未填匯款帳號
- **THEN** 付款指示顯示「請洽客服」並仍接受後續轉帳回報
