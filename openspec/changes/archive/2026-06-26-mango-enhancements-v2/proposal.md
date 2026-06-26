## Why

MVP 已上線並真人通關，但暴露幾個營運與體驗缺口：改價/改文案要動程式碼+重啟（非工程家人無法自助）、客人填錯資料只能整單重來、無常駐入口與商品圖（生鮮靠文字賣）、團隊對帳/出貨要逐列肉眼掃、系統異常非工程者看不到。本批增強在不動「SQLite 為真相、Sheets 為鏡像」核心架構下，補齊這些缺口，讓家人能自助營運。

## What Changes

**Phase A — 低風險速贏（不動架構）**
- 新增**圖文選單 Rich Menu**：常駐入口（下單/價目表/查訂單/回報/運費說明/客服），深連結既有 postback；`setup_richmenu.py` 一鍵註冊+上傳。
- 新增**對帳輔助呈現**：主表條件式格式（系統備註含⚠️標紅、狀態=已回報標黃）+ 待對帳篩選檢視（純 Sheets 設定，併入 `setup_sheet.py`）。
- 確認卡**加「修改」**：可回對應步驟改地址/數量，不整單重來（草稿 token 仍在）。
- 下單成功**改 Flex 卡**：銀行帳號獨立可長按複製 + 一鍵「我已轉帳回報」。

**Phase B — 架構核心（謹慎設計）**
- 定案**多分頁職責/擁有權結構**（訂單主表/揀貨表/待出貨清單/設定/商品/儀表/系統狀態）。
- 新增**試算表驅動設定**：價格/運費/文案搬到「設定」「商品」分頁，team 改免重啟。團隊擁有、系統唯讀。嚴格驗證（價格正整數、SKU 齊全、運費正數）；任一格非法**整批拒絕、沿用上一版好設定**並回寫狀態格；**SKU 為主鍵不可改**；改價**只影響新訂單**（舊單金額存 DB）。重載：60 秒 poll 順帶讀（設定分頁降頻 5 分鐘）、驗證過才**原子替換**記憶體設定。配額防護：衍生分頁僅變動時重建、多格寫 `batch_update`。
- 新增**系統心跳**：poll 每輪把最後成功時間+處理筆數+待補送筆數寫進「系統狀態」分頁。

**Phase C — 營運+視覺**
- 新增**待出貨清單分頁**：每張待出貨訂單一列（編號/收件人/電話/明細/箱數）供裝箱核對；系統衍生、整頁重建。
- 商品**圖片進 Flex**：價目表/規格選擇改帶照片的 Flex Carousel；圖放 app `/static`（不用 Drive，避免 Flex 載不出），需賣家提供素材。

## Capabilities

### New Capabilities
- `sheet-config`: 試算表「設定/商品」分頁驅動的價格/運費/文案，含嚴格驗證、原子重載、SKU 主鍵保護、配額防護、團隊擁有/系統唯讀。
- `rich-menu`: 圖文選單常駐入口，程式化註冊+上傳，深連結既有 postback 動作。
- `team-ops-views`: 團隊營運輔助——分頁職責/擁有權規範、對帳條件式格式+篩選、待出貨清單分頁、系統心跳/健康、儀表彙總。

### Modified Capabilities
- `order-conversation`: 確認卡新增「修改」編輯路徑；下單成功改 Flex（可複製帳號+一鍵回報）；選購流程可呈現商品圖。
- `line-messaging`: 新增含圖片的 Flex 訊息（商品圖、可複製帳號卡）。
- `product-pricing`: 價格/運費來源由設定檔改為試算表注入（經 sheet-config），新增上架開關；運費規則不變。
- `sheets-sync`: 配額防護（衍生分頁僅變動時重建、`batch_update`）；與多分頁擁有權結構整合。

## Impact

- 程式：`config/`（設定載入改為可重載 holder）、`adapters/sheets/`（讀設定分頁、心跳、待出貨清單、條件式格式）、`adapters/line/`（Rich Menu、Flex 圖片/可複製卡）、`services/conversation.py`（確認卡修改路徑）、`main.py`（poll 迴圈擴充、`/static` 路由）、新增 `scripts/setup_richmenu.py`。
- 依賴：無新套件（沿用 line-bot-sdk Rich Menu API、gspread batch_update、FastAPI StaticFiles）。
- 資料/設定：價格/運費/文案來源遷移至試算表（YAML 留作 fallback 種子）；匯款帳號**維持 .env**（不入共編文件）。商品圖片素材需賣家提供，存 app `/static`。
- 風險：設定非法值靜默生效、SKU 被改破壞關聯、Sheets API 配額——由驗證/回滾/保護/降頻化解（見 design）。
- 不做：把 Sheet 當資料庫（SQLite 仍唯一真相）、匯款帳號搬 Sheet、LLM 自由文字（另屬 Phase 2 §11）。
