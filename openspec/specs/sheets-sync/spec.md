# sheets-sync Specification

## Purpose
TBD - created by archiving change mango-groupbuy-mvp. Update Purpose after archive.
## Requirements
### Requirement: 訂單同步至試算表（欄位級擁有權）
系統 SHALL 在訂單成立後將其寫入 Google 試算表（背景任務，失敗重試並記錄）。DB MUST 為真相來源，試算表為同步鏡像。
同步 MUST 遵守欄位級擁有權：系統**只 append 新訂單列、只寫系統擁有的訂單欄**（編號/姓名/明細/總額等），
MUST NOT 整列重寫；「狀態」「物流單號」「備註」為**團隊擁有欄**，系統只回讀、永不覆寫。
每列 MUST 以鎖定的 `order_id` 欄為唯一鍵，比對一律依 `order_id` 而非列位置（容忍排序/插列）。

#### Scenario: 成立後寫入
- **WHEN** 一筆訂單成立
- **THEN** 該訂單以新列 append 至試算表，系統欄位完整、團隊欄留空待填

#### Scenario: 記錄下單者 LINE 名稱
- **WHEN** 訂單成立寫入試算表
- **THEN** 主表含「LINE名稱」欄，記錄下單者的 LINE 顯示名稱，供人工對帳/出貨時辨識要回覆的帳號（查不到時留空，不擋成單）

#### Scenario: 電話與數量保留原始字串
- **WHEN** 寫入電話或數量等可能含前導 0 的欄位
- **THEN** 系統以 RAW 寫入，保留電話前導 0（不被試算表當數字解析掉）

#### Scenario: 寫入暫時失敗
- **WHEN** Sheets API 暫時失敗
- **THEN** 系統重試並記錄，DB 訂單不受影響

#### Scenario: 不覆寫團隊欄
- **WHEN** 任何同步動作執行
- **THEN** 系統不修改既有列的狀態/物流單號/備註欄，團隊手改的值不被蓋掉

### Requirement: 出貨/對帳狀態回讀（依 order_id）
系統 SHALL 定時 poll 試算表的「狀態」與「物流單號」欄位變更並依 `order_id` 回寫 DB。狀態欄 MUST 為固定值下拉以避免解析失敗。
（實作備註：若 poll 延遲/配額成為問題，可改用 Apps Script `onEdit` webhook 推送變更。）

#### Scenario: 標記已對帳
- **WHEN** 團隊把某筆狀態改為「已對帳」
- **THEN** 系統依 order_id 回寫 DB 狀態為 paid

#### Scenario: 無效狀態值或列位移動
- **WHEN** 試算表狀態欄出現非預期值，或列被排序/插入導致位置改變
- **THEN** 系統依 order_id 比對、略過無效值並記錄警告，不回寫錯誤狀態、不誤觸他筆

### Requirement: 出貨通知 idempotency
系統 SHALL 確保每筆訂單的出貨通知**最多送一次**。DB MUST 有 `shipped_notified_at` 標記；
poll 偵測到「已出貨」時，MUST 僅對 `shipped_notified_at` 為空者推播，**push 成功後才寫入標記**。

#### Scenario: 首次標記已出貨
- **WHEN** poll 偵測某 order_id 狀態改為「已出貨」且 shipped_notified_at 為空
- **THEN** 系統回寫 DB（shipped + 物流單號），推播出貨通知，push 成功後寫入 shipped_notified_at

#### Scenario: push 失敗下輪補送
- **WHEN** 出貨通知 push 失敗（shipped_notified_at 仍為空）
- **THEN** 下一輪 poll 重新嘗試推播，不會永久漏送

#### Scenario: 已通知不重送
- **WHEN** poll 再次掃到同一筆「已出貨」且 shipped_notified_at 已有值
- **THEN** 系統不重複推播

### Requirement: 揀貨彙總分頁
系統 SHALL 維護一個獨立的「揀貨表」分頁，彙總**尚未出貨**（待付款/已回報/已對帳）訂單的各 SKU 待出貨總箱數與訂單數，供出貨揀貨查詢。此分頁為系統衍生資料，系統全擁有並於訂單成立與每輪 poll 後整頁重建。主表維持一單一列。

#### Scenario: 成立或狀態變更後更新揀貨表
- **WHEN** 有新訂單成立，或 poll 後有訂單狀態變更
- **THEN** 系統重建「揀貨表」，依（規格, 粒數）彙總待出貨總箱數、訂單數與總計

#### Scenario: 已出貨不計入揀貨
- **WHEN** 某訂單狀態為已出貨/已完成/取消
- **THEN** 該訂單不計入揀貨彙總

### Requirement: Sheets API 配額防護
系統 SHALL 控制試算表讀寫頻率以避免逼近 Google Sheets API 配額：衍生分頁（揀貨表/待出貨清單）MUST 僅在內容相對上一輪有變動時才重寫；設定分頁讀取 MUST 與訂單 poll 解耦並降頻（建議 5 分鐘）；同一輪的多格寫入 SHOULD 以 `batch_update` 合併。

#### Scenario: 無變動不重寫衍生分頁
- **WHEN** 一輪 poll 後待出貨彙總內容與上一輪相同
- **THEN** 系統略過該分頁重寫，不發出多餘寫入請求

#### Scenario: 設定降頻讀取
- **WHEN** 訂單 poll 每 60 秒執行
- **THEN** 設定分頁不必每輪讀取，依較低頻率（如每 5 分鐘）讀取一次

