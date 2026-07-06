# 芒果團購 LINE Bot（芒果狗）

> 本文件反映 2026-06-26 已上線狀態。

幫家人賣芒果的 LINE 訂購機器人。消費者透過 LINE 互動下單，系統以 SQLite 為真相記錄訂單、
鏡像至 Google 試算表供團隊共編出貨與對帳，並在出貨時主動 LINE 推播通知消費者。
家人可直接在試算表改價/上下架（免重啟）。

## 核心特性

| 面向 | 說明 |
|------|------|
| 下單 | 圖文選單 + Quick Reply 模板引導；選規格出**商品圖 Flex 卡**（缺圖退文字）；確認卡可**改收件/改品項** |
| 成單防呆 | 訂單成立唯一入口＝確認卡；**一次性 confirm token** 擋雙擊/逾時重送 |
| 金流 | **轉帳回報**半自動對帳，以 `order_id` 為鍵 + 金額 sanity check；成功後另發可長按複製的帳號 |
| 出貨 | 團隊在試算表改「已出貨」+ 單號 → 系統 poll 偵測 → **idempotent 推播**（每筆只送一次） |
| 團隊自助 | 試算表「商品/設定」分頁改價/運費/上下架，**5 分鐘內熱重載生效**（嚴格驗證 + 整批回滾） |
| 團隊可視 | 對帳條件式格式 + 待對帳篩選、揀貨表、待出貨清單、系統狀態心跳 |
| LLM 自由文字 | **Phase 2 未實作**（目前純模板，零 API 成本） |

## 商品結構

依**粒數**分級（顆數越少＝果越大＝越貴），共 **10斤 5 級 + 5斤 6 級 = 11 SKU**：

| 10斤箱裝 | 價 | 5斤禮盒裝 | 價 |
|---|---|---|---|
| 28粒裝 | 500 | 14粒裝 | 280 |
| 24粒裝 | 630 | 12粒裝 | 380 |
| 20粒裝 | 750 | 10粒裝 | 450 |
| 18粒裝 | 950 | 9粒裝 | 550 |
| 15粒裝 | 1150 | 7-8粒裝 | 680 |
| | | 6粒裝 | 800 |

**配送**：僅宅配。運費依同址總箱數：**1 箱 150、2 箱 250、3 箱以上以 2 箱一組累加**（3 箱 400、4 箱 500…）。
價格 / 運費 / 上下架可在試算表即時調整（種子值見 `config/products.yaml`）。

## 技術棧

Python + FastAPI、line-bot-sdk v3、SQLite（真相來源）、gspread（Google 試算表鏡像）、
Docker + Cloudflare 對外。分層：`domain`（純邏輯）← `services` ← `adapters`（line/sheets/db）。

## 文件導覽

| 文件 | 內容 |
|------|------|
| [docs/01-計劃書.md](docs/01-計劃書.md) | 原始計劃（歷史紀錄） |
| [docs/02-架構與技術選型.md](docs/02-架構與技術選型.md) | 系統架構、設定熱重載、部署、安全 |
| [docs/03-資料模型.md](docs/03-資料模型.md) | DB schema、catalog、試算表分頁/欄位 |
| [docs/04-對話流程.md](docs/04-對話流程.md) | 下單狀態機、入口、商品卡、修改、出貨通知 |
| [docs/05-待確認問題.md](docs/05-待確認問題.md) | 決策紀錄（已結案）+ 可後補營運填值 |
| [docs/06-eng-review.md](docs/06-eng-review.md) | MVP eng-review 報告（歷史紀錄） |
| [docs/07-部署.md](docs/07-部署.md) | 環境變數、一鍵腳本、商品圖、回退、安全 |
| [docs/08-營運手冊.md](docs/08-營運手冊.md) | **給家人的操作指南**（改價/對帳/出貨/補圖） |

規格真相在 `openspec/specs/`（9 capability）。

## 一鍵腳本

```bash
python scripts/verify_sheet.py     # 驗證試算表連線/權限
python scripts/setup_sheet.py      # 建立/設定所有分頁（冪等）
python scripts/setup_richmenu.py   # 建立圖文選單（可帶自訂底圖）
```

## 開發流程

遵循 SDD + 敏捷：Think → Spec → Plan → Build → Review → Test → Ship → Retro。
兩批 change（`mango-groupbuy-mvp`、`mango-enhancements-v2`）均已實作、真人驗收、歸檔於 `openspec/changes/archive/`。
