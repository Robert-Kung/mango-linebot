# sheet-config Specification

## Purpose
TBD - created by archiving change mango-enhancements-v2. Update Purpose after archive.
## Requirements
### Requirement: 試算表驅動設定
系統 SHALL 從試算表「設定」分頁（key→value：運費級距、面向客人文案）與「商品」分頁（SKU/規格/粒數/單價/上架）載入營運設定，使團隊不需改程式或重啟即可調整。這兩個分頁為**團隊擁有、系統唯讀**。設定不可用時系統 MUST 回退到內建種子值（YAML），不得中斷服務。

#### Scenario: 團隊改價免重啟
- **WHEN** 團隊在「商品」分頁更新某 SKU 單價
- **THEN** 系統於下一次設定重載後採用新價報價，不需改程式或重啟

#### Scenario: 設定分頁不可用時回退
- **WHEN** 設定/商品分頁讀取失敗或不存在
- **THEN** 系統沿用內建種子值（YAML）繼續運作，並記錄警告

### Requirement: 設定嚴格驗證與整批回滾
系統 SHALL 在載入設定時嚴格驗證：單價為正整數、運費為正數、SKU 集合須齊全且與系統已知主鍵一致。任一項非法時，系統 MUST 整批拒絕該次更新、沿用上一版通過驗證的設定，並於「系統狀態」分頁回寫告警（時間+原因）。系統 MUST NOT 讓部分非法值生效。

#### Scenario: 單一格非法不致全店錯價
- **WHEN** 某 SKU 單價被改成非數字或負數
- **THEN** 系統拒絕整批更新、沿用上一版好設定，並在系統狀態分頁標示「設定非法，沿用舊值」

#### Scenario: 缺漏 SKU 被拒
- **WHEN** 商品分頁的 SKU 數量不足或缺少必要欄位
- **THEN** 系統拒絕該次更新並告警，不以不完整目錄報價

### Requirement: SKU 為不可變主鍵
系統 SHALL 將 `SKU` 視為關聯訂單明細的不可變主鍵。偵測到 SKU 集合與系統已知主鍵不一致時，系統 MUST 拒絕該次重載並告警；`規格`/`粒數` 等顯示欄位變更則允許（僅影響顯示）。

#### Scenario: SKU 被改動
- **WHEN** 商品分頁的某 SKU 代碼被更動
- **THEN** 系統拒絕該次設定重載並告警，保護既有訂單關聯

#### Scenario: 僅改顯示名稱
- **WHEN** 團隊只更動某 SKU 的規格或粒數顯示文字
- **THEN** 系統接受，後續顯示採用新文字，SKU 主鍵不變

### Requirement: 原子熱重載與降頻
系統 SHALL 以單一設定持有物件（holder）提供設定，重載時於驗證全數通過後**原子替換** holder 內部參照，使讀取端永遠取得一致的舊版或新版（不出現半套）。設定分頁讀取 MUST 降頻（與訂單 poll 解耦，建議 5 分鐘一次）以節省 API 配額。

#### Scenario: 重載期間讀取一致
- **WHEN** 設定重載與一筆下單試算同時發生
- **THEN** 該筆試算取得完整的舊版或新版設定，不會混用半套

#### Scenario: 改價只影響新訂單
- **WHEN** 團隊調整單價後，已成立訂單被查詢
- **THEN** 舊訂單金額維持成立時存於 DB 的值，不被新價回溯改動

