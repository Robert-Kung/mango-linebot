# team-ops-views Specification

## Purpose
TBD - created by archiving change mango-enhancements-v2. Update Purpose after archive.
## Requirements
### Requirement: 分頁職責與擁有權結構
系統 SHALL 將試算表組織為職責分明的多分頁，並明確標示擁有權：訂單主表（系統 append + 團隊改狀態/物流/備註）、揀貨表與待出貨清單與系統狀態（系統全擁有、衍生）、設定與商品與儀表（團隊擁有、系統唯讀）。系統 MUST NOT 覆寫團隊擁有分頁；團隊操作 MUST NOT 需要編輯系統衍生分頁。

#### Scenario: 系統不覆寫團隊分頁
- **WHEN** 任何同步或重載動作執行
- **THEN** 系統不修改「設定/商品/儀表」分頁的團隊輸入內容

#### Scenario: 衍生分頁由系統維護
- **WHEN** 訂單或狀態變更
- **THEN** 系統重建「揀貨表/待出貨清單」，團隊無需手動維護這些分頁

### Requirement: 對帳輔助呈現
系統 SHALL 於主表提供對帳輔助：以條件式格式凸顯需處理列（系統備註含「⚠️」標紅、狀態為「已回報」標黃），並提供「待對帳」篩選檢視。此為呈現層設定，MUST NOT 改動訂單資料。

#### Scenario: 金額待確認列被凸顯
- **WHEN** 某訂單系統備註含金額待確認旗標
- **THEN** 該列以條件式格式標示，團隊一眼可見

#### Scenario: 待對帳篩選
- **WHEN** 團隊開啟「待對帳」篩選檢視
- **THEN** 僅顯示狀態為「已回報」的訂單

### Requirement: 待出貨清單分頁
系統 SHALL 維護「待出貨清單」分頁，每張待出貨訂單一列（訂單編號/收件人/電話/品項明細/箱數），供裝箱貼單逐單核對。此分頁為系統衍生、整頁重建，與揀貨彙總分頁互補。

#### Scenario: 裝箱核對
- **WHEN** 有待出貨訂單
- **THEN** 待出貨清單每筆一列，含收件人與品項明細供逐單裝箱核對

#### Scenario: 出貨後移出清單
- **WHEN** 某訂單標記已出貨
- **THEN** 下次重建時該筆自待出貨清單移除

### Requirement: 系統心跳與健康狀態
系統 SHALL 於每輪 poll 將健康資訊寫入「系統狀態」分頁：最後同步成功時間、本輪處理筆數、push 失敗待補送筆數。使非工程團隊也能判斷系統是否正常運作。

#### Scenario: 心跳更新
- **WHEN** poll 迴圈完成一輪
- **THEN** 系統狀態分頁的最後成功時間更新為當下

#### Scenario: 同步停擺可見
- **WHEN** poll 連續失敗
- **THEN** 心跳時間停止更新，團隊由此判斷系統異常

