# rich-menu Specification

## Purpose
TBD - created by archiving change mango-enhancements-v2. Update Purpose after archive.
## Requirements
### Requirement: 圖文選單常駐入口
系統 SHALL 提供一個程式化建立的 LINE 圖文選單（Rich Menu）作為常駐入口，按鈕深連結到既有的 postback 動作（下單/價目表/查訂單/回報/運費說明/客服）。選單 MUST 可由腳本一鍵註冊並上傳選單底圖、設為預設選單。

#### Scenario: 點選單下單
- **WHEN** 使用者點圖文選單的「立即下單」
- **THEN** 系統觸發既有下單流程（等同 `act=start`）

#### Scenario: 一鍵註冊
- **WHEN** 管理者執行 setup 腳本
- **THEN** 系統建立圖文選單、上傳底圖並設為所有使用者的預設選單

### Requirement: 運費說明與客服入口
系統 SHALL 為圖文選單新增「運費說明」與「客服」動作：運費說明回覆目前運費規則（取自設定）；客服回覆賣家指定的聯絡方式。

#### Scenario: 查運費說明
- **WHEN** 使用者點「運費說明」
- **THEN** 系統回覆目前運費級距（1 箱與 2 箱以上費率）

#### Scenario: 找客服
- **WHEN** 使用者點「客服」
- **THEN** 系統回覆賣家設定的聯絡方式（未設定時提示稍後客服回覆）

