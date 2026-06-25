# product-pricing Specification

## Purpose
TBD - created by archiving change mango-groupbuy-mvp. Update Purpose after archive.
## Requirements
### Requirement: 商品目錄
系統 SHALL 從設定檔載入商品目錄，含 2 規格（10斤箱裝、5斤禮盒裝）各 5 個粒數級，共 10 個 SKU，每個 SKU 有規格、粒數級、單價。

#### Scenario: 列出價目表
- **WHEN** 使用者要求看商品/價格
- **THEN** 系統回覆全部 10 個 SKU 的規格、粒數級與單價

#### Scenario: 改價不需改程式
- **WHEN** 管理者更新設定檔的某 SKU 單價並重載
- **THEN** 後續報價採用新價，程式碼不需變更

### Requirement: 運費試算（依同址箱數）
系統 SHALL 依「同一收件地址的總箱數」計算運費，採兩級單一費率：**1 箱 = 150；2 箱（含）以上一律 = 250**。費率值 MUST 由設定檔提供（`fee_by_boxes.1` 與 `fee_2plus`），改價不需改程式。每個 SKU 數量 1 計為 1 箱，箱數＝同址明細數量總和。

#### Scenario: 一箱
- **WHEN** 訂單同址總箱數為 1
- **THEN** 運費為 150

#### Scenario: 兩箱同址
- **WHEN** 訂單同址總箱數為 2
- **THEN** 運費為 250

#### Scenario: 三箱以上
- **WHEN** 訂單同址總箱數為 3 或更多
- **THEN** 運費一律為 250，確認卡正常算出總額自助結帳

