# order-conversation Specification

## Purpose
TBD - created by archiving change mango-groupbuy-mvp. Update Purpose after archive.
## Requirements
### Requirement: 模板引導下單
系統 SHALL 以狀態機引導使用者完成選購：選規格 → 選粒數級 → 輸入數量 → 可加品項 → 輸入收件資訊（姓名、電話、地址）→ 確認。每步以 Quick Reply 提供選項。

#### Scenario: 完整模板下單
- **WHEN** 使用者依序選 10斤箱裝、18粒裝、數量 1、填妥收件資訊
- **THEN** 系統產生含明細與運費的訂單草稿並進入確認步驟

#### Scenario: 加購多項
- **WHEN** 使用者在「是否再加一項」選擇加購
- **THEN** 系統回到選規格步驟並保留既有品項於草稿

#### Scenario: 收件資訊可斜線或換行分隔
- **WHEN** 使用者輸入收件資訊，以斜線（/／）或換行分隔姓名、電話、地址
- **THEN** 系統皆能正確解析；電話經基本檢核（位數）、地址非空，格式不符則提示重填

### Requirement: 歡迎與閒置引導
系統 SHALL 在使用者加好友（follow）時主動發送歡迎訊息，附帶可點選的主選單（下單／價目表／查訂單／回報）。閒置狀態下收到無法辨識的文字 MUST 回覆歡迎/選單，而非直接進入下單流程；下單途中收到非預期文字 MUST 提示改用按鈕並保留既有進度。

#### Scenario: 加好友
- **WHEN** 使用者加入好友
- **THEN** 系統發送歡迎訊息與主選單按鈕

#### Scenario: 閒置打招呼
- **WHEN** 閒置使用者輸入與指令無關的文字（如「嗨」）
- **THEN** 系統回覆歡迎與選單，不直接建立下單草稿

#### Scenario: 下單途中誤打字
- **WHEN** 使用者在需要點按鈕的步驟改打自由文字
- **THEN** 系統提示改用按鈕並保留目前進度，不重置流程

### Requirement: 訂單確認卡為成立唯一入口
系統 SHALL 在訂單成立前以 Flex「確認卡」呈現完整明細、運費與總額；訂單 MUST 僅在使用者按下「確認下單」後才成立並持久化。任何來源（含 LLM 解析）的草稿都 MUST 經此確認。

#### Scenario: 確認成立
- **WHEN** 使用者於確認卡按「確認下單」
- **THEN** 系統建立訂單、狀態為 pending_payment，並回覆付款指示

#### Scenario: 取消草稿
- **WHEN** 使用者於確認卡按「取消」
- **THEN** 系統丟棄草稿，不建立任何訂單記錄

#### Scenario: 防重複成單（一次性 token）
- **WHEN** 使用者對同一張確認卡重複按「確認下單」，或 LINE 因逾時重送同一 postback 事件
- **THEN** 系統以草稿 session 的一次性 token 原子地成立訂單：第一次消費 token 並建立唯一一筆訂單，後續攜帶同 token 的事件被視為重複、不再建立

### Requirement: 自由文字 LLM fallback
系統 SHALL 在使用者輸入自由文字時，嘗試以 LLM 解析為結構化訂單草稿；解析成功進入確認卡，解析失敗或不完整 MUST 退回模板引導。LLM MUST NOT 直接成立訂單。

#### Scenario: 成功解析
- **WHEN** 使用者輸入「我要一箱10斤18粒裝」
- **THEN** 系統解析為對應 SKU 草稿並出確認卡供核對

#### Scenario: 無法解析
- **WHEN** 使用者輸入與商品無關或無法解析的文字
- **THEN** 系統回到模板引導第一步，不產生錯誤草稿

### Requirement: 草稿逾時清除
系統 SHALL 在對話 session 逾時（預設 30 分鐘無互動）後清除未確認草稿並回到閒置狀態。

#### Scenario: 逾時
- **WHEN** 使用者開始下單但超過逾時時間未完成
- **THEN** 草稿被清除，下次互動從頭開始

