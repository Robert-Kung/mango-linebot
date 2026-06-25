# 分三階段。每階段可獨立部署/回退。每個功能單元完成即補測試。

## 1. Phase A — 圖文選單 Rich Menu

- [ ] 1.1 新增 `act=faq`（運費說明，取自設定/種子值）與 `act=contact`（客服，文案）postback 處理
- [ ] 1.2 LINE adapter：Rich Menu 建立/上傳/設預設的封裝（line-bot-sdk v3 RichMenu API）
- [ ] 1.3 `scripts/setup_richmenu.py`：一鍵建立 6 格選單 + 上傳底圖 + 設為預設（含簡易底圖 fallback）
- [ ] 1.4 測試：postback `faq`/`contact` 回覆內容；選單按鈕 data 對應既有動作

## 2. Phase A — 對帳輔助呈現（Sheets 設定）

- [ ] 2.1 `setup_sheet.py` 擴充：主表條件式格式（系統備註含⚠️標紅、狀態=已回報標黃）
- [ ] 2.2 `setup_sheet.py` 擴充：建立「待對帳」篩選檢視（狀態=已回報）
- [ ] 2.3 文件：對帳工作流說明（docs）

## 3. Phase A — 確認卡「修改」+ 下單成功卡片化

- [ ] 3.1 確認卡新增「修改收件」「修改品項」按鈕（postback `act=edit_addr`/`act=edit_items`）
- [ ] 3.2 conversation：CONFIRM 態接修改→回對應步驟、保留草稿其餘欄位、**重新核發 confirm token**（舊確認作廢）、重出確認卡
- [ ] 3.3 品項編輯：可改數量/移除單項（購物車檢視）
- [ ] 3.4 下單成功改 Flex：可複製匯款帳號區塊 + 「我已轉帳回報」按鈕（帳號未設顯示請洽客服）
- [ ] 3.5 測試：修改地址/品項保留其餘欄位；**修改後舊 token 失效、新 token 可成單（防修改卡死/重複成單）**；成功卡一鍵回報進回報流程

## 4. Phase B1 — 設定讀取核心（sheet-config，e2e 主幹）

- [ ] 4.1 `ConfigSnapshot`（frozen：catalog+運費+文案）+ `ConfigHolder`：單次指派替換、`get()` 取整個 snapshot（不可逐欄 re-read）
- [ ] 4.2 設定載入器：讀「商品/設定」分頁 → 嚴格驗證（正整數價、運費正數、10 SKU 齊全；SKU 集合須等於**種子主鍵集合**，不可變）
- [ ] 4.3 驗證失敗整批拒絕：沿用上一版好 snapshot + 回寫「系統狀態」告警格（時間+原因）
- [ ] 4.4 上架開關：下架 SKU 不入選購清單；**成立時草稿含已下架 SKU → 提示重選、不可 500**；既有訂單不受影響
- [ ] 4.5 YAML 降為種子/fallback：Sheet 不可用回退內建值，不中斷服務
- [ ] 4.6 **holder 注入接線**：`ConversationService`/`OrderService`/`PaymentService` 改持 holder；`handle_text`/`create_from_draft` 進入時取當輪 snapshot；`messages.py`(price_list/confirm_card)、`quote_order` 吃該 snapshot
- [ ] 4.7 重載排程：設定分頁降頻讀取（5 分鐘，與 60 秒 poll 解耦），poll I/O 包 `asyncio.to_thread`
- [ ] 4.8 測試：合法重載**新進對話拿到新價**（非只測 holder）、非法整批拒絕沿用舊值、SKU 改動被拒、改價不回溯舊單、**並發讀寫永不見半套混版**、草稿含下架 SKU 的處理

## 5. Phase B2 — 分頁結構 / 心跳 / 配額防護（可視性）

- [ ] 5.1 定義分頁清單與擁有權常數（訂單主表/揀貨表/待出貨清單/設定/商品/儀表/系統狀態）
- [ ] 5.2 `setup_sheet.py`：建立缺少分頁、以現值預填「設定/商品」、SKU 與系統欄加保護範圍（**失敗只告警不阻斷部署**）、擁有權底色
- [ ] 5.3 系統心跳：最後成功時間、本輪處理筆數、push 失敗待補送筆數（**來源為補送佇列；無持久化來源則標近似**）
- [ ] 5.4 配額預算落地：心跳與衍生分頁寫入合併 `batch_update`；確認每分鐘寫入次數 < 配額上限
- [ ] 5.5 測試：心跳格內容、連續失敗時間不更新；配額：無變動該輪不額外寫

## 6. Phase C — 待出貨清單分頁

- [ ] 6.1 純函式：待出貨訂單 → 每筆一列（編號/收件人/電話/明細/箱數）
- [ ] 6.2 SheetsSync：重建「待出貨清單」分頁（系統全擁有、整頁重建）
- [ ] 6.3 配額防護：揀貨表/待出貨清單比對內容、僅變動時重寫；多格寫用 batch_update
- [ ] 6.4 測試：清單內容正確、已出貨移出、無變動不重寫

## 7. Phase C — 商品圖片進 Flex

- [ ] 7.1 FastAPI `/static` 路由（StaticFiles，公開唯讀）；`PUBLIC_BASE_URL` 非 https 時啟動告警（Flex hero 會被拒載）
- [ ] 7.2 商品圖對映設定（SKU/規格 → 圖檔名）；缺圖退純文字
- [ ] 7.3 價目表/規格選擇改 Flex Carousel（hero 圖指向 PUBLIC_BASE_URL/static）
- [ ] 7.4 測試：有圖出 Flex、缺圖退純文字不報錯

## 8. 驗收

- [ ] 8.1 各 Phase 獨立部署驗證（A 純加值、B1 設定重載 e2e、B2 心跳/配額、C 視覺）
- [ ] 8.2 全測試綠 + 容器 build/啟動 + golden path 不回歸
- [ ] 8.3 真人試：team 改價/文案免重啟生效、客人見 Rich Menu+確認卡修改
