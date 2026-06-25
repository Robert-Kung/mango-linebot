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
- **可重載：holder + immutable snapshot + 原子替換**。記憶體放一個 `ConfigHolder`，其內部持有**單一 frozen `ConfigSnapshot`(catalog, shipping, copy)**。重載＝組好整個新 snapshot →**單次** `holder.current = snap` 指派。讀方一次 `holder.get()` 取得整個 snapshot 後不得逐欄 re-read，確保永遠拿到一致的舊版**或**新版、不會半套（修正競態：禁止逐欄更新 holder）。理由：webhook 無狀態、需熱更新且讀取不中斷。替代：每次請求讀 Sheet（配額爆、慢）/ 重啟（家人做不到）。
- **holder 注入契約（熱重載生效的關鍵）**：現況 `ConversationService`/`OrderService` 於 `build_app()` 把 `catalog` 一次性綁進 instance attribute，重載不會生效。改為 service 持有 **`holder`（或 `get_config()` callable）而非 catalog 值物件**；每次進入 `handle_text`/`create_from_draft` 時 `cfg = holder.get()` 取**當輪快照**，`quote_order`/`price_list`/`confirm_card` 都吃這個快照。簽章需改：`ConversationService`/`OrderService`/`PaymentService` 與 `messages.py`(price_list/confirm_card)。理由：避免「換了 holder 內部 reference 但 service 早抓走舊值」導致線上永不更新。
- **配額預算（每分鐘寫入上限 60/user）**：列最壞情況——心跳、揀貨表、待出貨清單、回報突發。心跳「最後成功時間」每輪都變會固定高頻寫，故**心跳與揀貨/待出貨合併成單次 `batch_update`**，且衍生分頁僅內容變動才寫；設定分頁讀取與 60 秒 poll 解耦、降頻 5 分鐘。確保每分鐘寫入次數遠低於配額。
- **poll I/O 不阻塞 event loop**：poll loop 內所有同步 gspread 呼叫包 `asyncio.to_thread(...)`，避免新增分頁讀寫拉長單輪阻塞、拖慢 webhook 200 回應（既有技術債，本批順手修）。
- **驗證即閘門，失敗整批拒絕**。價格正整數、運費正數、10 SKU 齊全、SKU 集合不可變。任一格非法→**保留上一版好設定**、於「系統狀態/設定」回寫 `⚠️時間+原因`。理由：一格打錯不可變成全店 $0。替代：逐格容錯（風險：部分生效造成不一致）。
- **SKU 為不可變主鍵**。`SKU` 關聯 DB 訂單明細；偵測到 SKU 集合變動即拒絕該次重載並告警；`規格/粒數` 可改（僅影響顯示）。Sheets 端建議對 SKU 欄加「保護範圍」。
- **改價只影響新訂單**。舊單金額已存 DB（真相），重載不回溯。與現架構天然相容，需對 team 文件化。
- **分頁擁有權雙向切割**：訂單主表＝系統 append+團隊改狀態欄；揀貨/待出貨/系統狀態＝系統全擁有（衍生）；設定/商品/儀表＝團隊擁有、系統唯讀。每類用底色標示、SKU/系統欄加保護範圍。
- **配額防護**：設定分頁**降頻**（5 分鐘讀一次，與 60 秒 poll 解耦）；衍生分頁（揀貨/待出貨）**比對內容雜湊、僅變動時重寫**；多格寫入用 `batch_update` 合併。理由：疊加多分頁讀寫後每分鐘 API 次數會逼近 Sheets 配額。
- **Rich Menu 程式化**：用 Messaging API 建立+上傳選單圖，按鈕走既有 postback（`act=start/price/my_orders/report` + 新 `act=faq`、客服）。理由：版控、可重現、零後端動。替代：OA Manager 手動拉（不可版控）。
- **商品圖片自託管**：圖放 app `/static`（FastAPI StaticFiles），Flex `hero.url` 指向 `PUBLIC_BASE_URL/static/...`。理由：Google Drive 公開連結對 LINE Flex 不穩（重導/cookie）。替代：外部圖床（多一個依賴）。
- **確認卡「修改」**：confirm 狀態接 `act=edit_addr`/`act=edit_items`→回對應步驟、保留草稿其餘欄位。修改一律**重新核發 confirm token**（草稿已變、舊確認作廢），避免「修改前已點過 confirm（token 已消費）→ 修改後再 confirm 卻說已處理」的卡死。理由：堵漏斗末端流失。

## Risks / Trade-offs

- [設定非法值靜默生效] → 嚴格驗證 + 整批拒絕 + 回寫告警格；team 看得到「沿用舊值」。
- [SKU 被改破壞歷史訂單關聯] → SKU 視為不可變主鍵，變動即拒絕重載 + Sheets 保護範圍。
- [Sheets API 配額爆 → 同步停擺] → 設定降頻、衍生分頁雜湊比對、batch_update；心跳讓 team 看得出停擺。
- [熱重載競態] → holder 持單一 frozen snapshot、單次指派；讀方一次取整個 snapshot，永遠拿到完整一致的舊版或新版、不半套。
- [改價後降頻空窗：5 分鐘內新單仍舊價] → 已知取捨；舊價入 DB 即真相不回溯。對 team 文件化「待系統狀態顯示已套用再宣告新價」；可選手動觸發重載。
- [保護範圍只防呆非防駭] → team 仍可移除；真正保證在載入器 SKU 不可變驗證。保護設定失敗只告警不阻斷。
- [poll 同步 gspread 阻塞 event loop] → poll I/O 包 `asyncio.to_thread`；本批新增分頁讀寫會放大此既有債，順手修。
- [進行中草稿含已下架 SKU] → 成立時明確處理（提示重選，不可 500）。
- [心跳每輪固定寫破壞配額防護] → 心跳與衍生分頁合併 `batch_update`、或降頻；納入配額預算估算。
- [商品圖 /static 隨 app 部署] → 圖進版控或掛 volume；缺圖時 Flex 退純文字不報錯。`PUBLIC_BASE_URL` 非 https 時 Flex hero 會被 LINE 拒載 → 啟動前置檢查/告警。
- [Rich Menu 與 Quick Reply 重複] → Rich Menu 為常駐入口、Quick Reply 為情境引導，定位不同可並存。Rich Menu 上傳失敗 fail-loud（中止、不留半套選單）。

## Migration Plan

- 部署：①程式上線（讀 Sheet 設定，Sheet 缺值則用 YAML 種子，向後相容）②跑 `setup_sheet.py` 建「設定/商品/系統狀態」分頁並以現值預填、設保護範圍與條件式格式 ③跑 `setup_richmenu.py` 上傳選單 ④放商品圖到 `/static`。
- 回退：移除 Rich Menu（API 刪）、設定分頁讀取失敗自動回退 YAML、確認卡「修改」為純增量可關。各 Phase 獨立可部署、可單獨回退。

## Open Questions

- 商品照片素材由賣家提供（張數/規格對應）— 影響 Phase C 排程，不擋 A/B。
- 「客服」動作要轉真人 LINE 還是顯示電話/營業時間 — 待賣家給聯絡方式。
- 儀表分頁要哪些統計欄位（各狀態數/待對帳額/本季營收）— 待 team 確認偏好。
- 設定降頻 5 分鐘空窗是否可接受，或要做「手動觸發重載」入口 — 待賣家決定可接受延遲。
- SKU 已知主鍵集合以 **YAML 種子為單一真相**；Sheet 只能改價/顯示/上架，不能新增/改 SKU 代碼 — 待確認此約束無礙未來加品項（加品項＝改種子+部署）。
