# order-management Specification

## Purpose
TBD - created by archiving change mango-groupbuy-mvp. Update Purpose after archive.
## Requirements
### Requirement: 訂單資料與編號
系統 SHALL 為每筆成立訂單產生可讀編號，並保存收件資訊、品項明細（含單價與小計）、運費、總額、狀態、時間戳，以及下單者的 LINE 顯示名稱（供人工辨識帳號）。未確認草稿 MUST NOT 進入正式訂單儲存。

#### Scenario: 成立後落地
- **WHEN** 訂單經確認卡成立
- **THEN** 系統產生唯一訂單編號並完整保存上述欄位（含下單者 LINE 顯示名稱，查不到時留空）

### Requirement: 訂單狀態流轉
系統 SHALL 依下列狀態流轉訂單：draft → pending_payment → paid_reported → paid → shipped → done，並允許 cancelled。狀態轉移 MUST 只允許合法路徑。

#### Scenario: 合法流轉
- **WHEN** 一筆 pending_payment 訂單收到轉帳回報
- **THEN** 狀態變為 paid_reported

#### Scenario: 非法流轉被拒
- **WHEN** 嘗試把 done 訂單改回 pending_payment
- **THEN** 系統拒絕該轉移並保持原狀態

### Requirement: 消費者自助查詢與取消
系統 SHALL 讓使用者查詢自己的訂單與狀態，並允許取消狀態為 pending_payment 的訂單；MUST NOT 洩漏他人訂單。

#### Scenario: 查詢自己的訂單
- **WHEN** 使用者要求查訂單
- **THEN** 系統只回該 LINE user 的訂單清單與狀態

#### Scenario: 取消待付款訂單
- **WHEN** 使用者取消一筆 pending_payment 訂單
- **THEN** 狀態變為 cancelled

#### Scenario: 不可取消已出貨
- **WHEN** 使用者嘗試取消 shipped 訂單
- **THEN** 系統拒絕並提示聯絡客服

