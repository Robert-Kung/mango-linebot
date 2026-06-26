# product-pricing Specification

## Purpose
TBD - created by archiving change mango-groupbuy-mvp. Update Purpose after archive.
## Requirements
### Requirement: 商品目錄
系統 SHALL 載入商品目錄，含 2 規格（10斤箱裝、5斤禮盒裝）各 5 個粒數級，共 10 個 SKU，每個 SKU 有規格、粒數級、單價與上架狀態。目錄來源 SHALL 為試算表「商品」分頁（經 sheet-config 注入），試算表不可用時回退至內建種子值（YAML）。下架的 SKU MUST NOT 出現在客人可選購清單，但既有訂單與其歷史明細不受影響。

#### Scenario: 列出價目表
- **WHEN** 使用者要求看商品/價格
- **THEN** 系統回覆所有**上架**的 SKU 之規格、粒數級與單價

#### Scenario: 改價不需改程式
- **WHEN** 團隊更新「商品」分頁的某 SKU 單價並通過驗證重載
- **THEN** 後續報價採用新價，程式碼不需變更、不需重啟

#### Scenario: 下架不可選購
- **WHEN** 團隊將某 SKU 上架狀態設為否
- **THEN** 該 SKU 不出現在選購流程，但不影響含該 SKU 的既有訂單

#### Scenario: 進行中草稿含已下架 SKU
- **WHEN** 使用者草稿已加入某 SKU，團隊隨後將其下架，使用者再按確認成立
- **THEN** 系統明確提示該品項已下架請重選，不得發生未處理例外（500）

### Requirement: 運費試算（依同址箱數）
系統 SHALL 依「同一收件地址的總箱數」計算運費，採兩級單一費率：**1 箱 = 150；2 箱（含）以上一律 = 250**。費率值 SHALL 由設定提供（試算表「設定」分頁，經 sheet-config 注入；不可用時回退內建種子值），改價不需改程式或重啟。每個 SKU 數量 1 計為 1 箱，箱數＝同址明細數量總和。

#### Scenario: 一箱
- **WHEN** 訂單同址總箱數為 1
- **THEN** 運費為設定的 1 箱費率（種子值 150）

#### Scenario: 兩箱同址
- **WHEN** 訂單同址總箱數為 2
- **THEN** 運費為設定的 2 箱以上費率（種子值 250）

#### Scenario: 三箱以上
- **WHEN** 訂單同址總箱數為 3 或更多
- **THEN** 運費一律為 2 箱以上費率，確認卡正常算出總額自助結帳

