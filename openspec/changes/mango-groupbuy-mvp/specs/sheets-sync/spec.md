## ADDED Requirements

### Requirement: 訂單同步至試算表（欄位級擁有權）
系統 SHALL 在訂單成立後將其寫入 Google 試算表（背景任務，失敗重試並記錄）。DB MUST 為真相來源，試算表為同步鏡像。
同步 MUST 遵守欄位級擁有權：系統**只 append 新訂單列、只寫系統擁有的訂單欄**（編號/姓名/明細/總額等），
MUST NOT 整列重寫；「狀態」「物流單號」「備註」為**團隊擁有欄**，系統只回讀、永不覆寫。
每列 MUST 以鎖定的 `order_id` 欄為唯一鍵，比對一律依 `order_id` 而非列位置（容忍排序/插列）。

#### Scenario: 成立後寫入
- **WHEN** 一筆訂單成立
- **THEN** 該訂單以新列 append 至試算表，系統欄位完整、團隊欄留空待填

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
