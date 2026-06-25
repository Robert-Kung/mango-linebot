## Context

MVP 已上線（commit 8819062 歸檔）：SQLite 為真相、Google Sheets 為團隊鏡像+操作介面；純模板對話；60 秒 poll 回讀團隊欄並觸發出貨通知（idempotent）。設定目前散在三處：價格/運費於 `config/products.yaml`（改要動檔+重啟）、文案寫死於 `messages.py`、匯款帳號於 `.env`。本批增強讓家人能自助營運，核心是把「team 高頻改、改錯可驗證」的設定搬進試算表，並補齊客人體驗與團隊可視性。本設計聚焦架構取捨；需求見各 capability spec。

## Goals / Non-Goals

**Goals:**
- 價格/運費/文案 team 可在試算表自助改、免重啟、改錯不會讓系統當或報錯價。
- 維持 SQLite 為唯一真相；設定遷移與既有「欄位級擁有權」一致、可回滾。
- 客人動線補強（常駐入口、修改路徑、商品圖）不增加成單路徑風險。
- 新增的 Sheets 讀寫不讓 API 配額爆掉。

**Non-Goals:**
- 把 Sheet 當資料庫（訂單真相仍在 SQLite）。
- 匯款帳號搬進 Sheet（機密不入共編文件）。
- LLM 自由文字解析（屬另一個 Phase 2 change §11）。
- 後台管理 UI、即時庫存鎖。

## Decisions

- **設定來源：試算表「設定」「商品」分頁，YAML 降為種子/fallback**。`load_catalog()` 與設定改為從 Sheet 讀；Sheet 不可用或驗證失敗時回退到 YAML 內建值。理由：team 自助 vs 工程瓶頸。替代：純 YAML（現況，要重啟）/ 後台 UI（過重）。
- **可重載：holder + 原子替換**。記憶體放一個 `ConfigHolder`（持有 catalog + 文案 + 運費），poll 迴圈讀設定→**驗證全通過才換 holder 內部 reference**（單一指派，無鎖讀）。理由：webhook 無狀態、需熱更新且讀取不中斷。替代：每次請求讀 Sheet（配額爆、慢）/ 重啟（家人做不到）。
- **驗證即閘門，失敗整批拒絕**。價格正整數、運費正數、10 SKU 齊全、SKU 集合不可變。任一格非法→**保留上一版好設定**、於「系統狀態/設定」回寫 `⚠️時間+原因`。理由：一格打錯不可變成全店 $0。替代：逐格容錯（風險：部分生效造成不一致）。
- **SKU 為不可變主鍵**。`SKU` 關聯 DB 訂單明細；偵測到 SKU 集合變動即拒絕該次重載並告警；`規格/粒數` 可改（僅影響顯示）。Sheets 端建議對 SKU 欄加「保護範圍」。
- **改價只影響新訂單**。舊單金額已存 DB（真相），重載不回溯。與現架構天然相容，需對 team 文件化。
- **分頁擁有權雙向切割**：訂單主表＝系統 append+團隊改狀態欄；揀貨/待出貨/系統狀態＝系統全擁有（衍生）；設定/商品/儀表＝團隊擁有、系統唯讀。每類用底色標示、SKU/系統欄加保護範圍。
- **配額防護**：設定分頁**降頻**（5 分鐘讀一次，與 60 秒 poll 解耦）；衍生分頁（揀貨/待出貨）**比對內容雜湊、僅變動時重寫**；多格寫入用 `batch_update` 合併。理由：疊加多分頁讀寫後每分鐘 API 次數會逼近 Sheets 配額。
- **Rich Menu 程式化**：用 Messaging API 建立+上傳選單圖，按鈕走既有 postback（`act=start/price/my_orders/report` + 新 `act=faq`、客服）。理由：版控、可重現、零後端動。替代：OA Manager 手動拉（不可版控）。
- **商品圖片自託管**：圖放 app `/static`（FastAPI StaticFiles），Flex `hero.url` 指向 `PUBLIC_BASE_URL/static/...`。理由：Google Drive 公開連結對 LINE Flex 不穩（重導/cookie）。替代：外部圖床（多一個依賴）。
- **確認卡「修改」**：confirm 狀態接 `act=edit_addr`/`act=edit_items`→回對應步驟、保留草稿其餘欄位與 token。理由：堵漏斗末端流失。

## Risks / Trade-offs

- [設定非法值靜默生效] → 嚴格驗證 + 整批拒絕 + 回寫告警格；team 看得到「沿用舊值」。
- [SKU 被改破壞歷史訂單關聯] → SKU 視為不可變主鍵，變動即拒絕重載 + Sheets 保護範圍。
- [Sheets API 配額爆 → 同步停擺] → 設定降頻、衍生分頁雜湊比對、batch_update；心跳讓 team 看得出停擺。
- [熱重載競態] → 單一 holder reference 原子指派，讀方永遠拿到完整一致的舊或新版本，不會半套。
- [商品圖 /static 隨 app 部署] → 圖進版控或掛 volume；缺圖時 Flex 退純文字不報錯。
- [Rich Menu 與 Quick Reply 重複] → Rich Menu 為常駐入口、Quick Reply 為情境引導，定位不同可並存。

## Migration Plan

- 部署：①程式上線（讀 Sheet 設定，Sheet 缺值則用 YAML 種子，向後相容）②跑 `setup_sheet.py` 建「設定/商品/系統狀態」分頁並以現值預填、設保護範圍與條件式格式 ③跑 `setup_richmenu.py` 上傳選單 ④放商品圖到 `/static`。
- 回退：移除 Rich Menu（API 刪）、設定分頁讀取失敗自動回退 YAML、確認卡「修改」為純增量可關。各 Phase 獨立可部署、可單獨回退。

## Open Questions

- 商品照片素材由賣家提供（張數/規格對應）— 影響 Phase C 排程，不擋 A/B。
- 「客服」動作要轉真人 LINE 還是顯示電話/營業時間 — 待賣家給聯絡方式。
- 儀表分頁要哪些統計欄位（各狀態數/待對帳額/本季營收）— 待 team 確認偏好。
