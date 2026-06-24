## Context

家人賣季節性芒果，先做同事/親友團購驗證。已拍板：混合互動（模板為主＋LLM fallback＋確認卡）、先小規模架構預留擴張、金流走轉帳回報（帳號後補）、部署於自有 Docker 主機並經 Cloudflare Tunnel 對外。完整背景見 `docs/01~05`。本設計只談架構與技術取捨，需求見各 capability spec。

## Goals / Non-Goals

**Goals:**
- 業務邏輯（下單、運費、狀態流轉）與 I/O（LINE、Sheets、DB）清楚分層，未來換 Postgres/加 queue/加庫存鎖只動 adapter。
- 訂單成立唯一入口＝確認卡；LLM 僅解析不成單。
- DB 為真相來源，試算表為團隊操作鏡像，出貨/對帳由試算表單向觸發。
- 零對外開 port 的安全部署。

**Non-Goals:**
- 即時庫存管控與超賣鎖（對外公開才需要，Phase 2）。
- LINE Pay 線上付款（Phase 2）。
- 後台管理介面（先用試算表）。
- 多收件地址拆單（一單一地址）。

## Decisions

- **分層**：`domain`（Order/Pricing/狀態機，純邏輯不依賴框架）← `service` ← `adapters`（line / sheets / db / llm）。adapter 以 interface 注入，便於測試與替換。理由：呼應模組化原則，讓 SQLite→Postgres、加 queue 為局部變更。
- **DB：SQLite（預留 Postgres）**。小團購併發低，單檔足夠；經 repository interface 抽象。替代：直接上 Postgres — 對 MVP 過重。
- **Sheets 為鏡像非真相**：成立寫入走背景任務+重試；出貨/對帳改為「試算表→系統」單向 poll（狀態欄用資料驗證下拉固定值）。替代：純試算表當資料庫 — 併發與一致性差，且難觸發推播。
- **對話狀態**：每 user 一 session 存 DB（step + draft_order JSON），逾時清除。理由：webhook 無狀態，需外存對話進度。
- **LLM 邊界**：僅自由文字 → 結構化草稿，結果一律回確認卡。實作前查 `/claude-api` 確認 model id，不憑記憶。替代：LLM 直接成單 — 誤判風險不可接受。
- **對外通道：Cloudflare Tunnel**。cloudflared 容器 outbound 連 Cloudflare，免開 443/免固定 IP/免自管 TLS。替代：Caddy + 開 443 + DDNS — 需動防火牆、暴露面較大。
- **運費以箱數查表 + fallback**：未設定箱數不自行推算，標記需人工確認，避免錯報。

## Risks / Trade-offs

- [Sheets poll 有延遲/配額] → poll 間隔可設定 + 重試；DB 為真相，延遲只影響通知時效。可後續改 Apps Script webhook 即時化。
- [LLM 解析錯誤] → 一律經確認卡人工核對；解析失敗退模板。
- [轉帳末五碼撞號] → 同存金額+末五碼+時間，最終人工勾稽。
- [SQLite 併發瓶頸] → MVP 量小可接受；repository 抽象保留換 Postgres。
- [個資外洩] → 查詢限本人 LINE user；金鑰走 .env/secret；試算表限共用對象。
- [Cloudflare Tunnel 單點] → 同事團購可接受；異常時手動重啟 cloudflared。

## Migration Plan

新專案，無資料遷移。部署：建 LINE Channel→填 token；Cloudflare 建 Named Tunnel→填 token；建試算表共用給 Service Account；`docker compose up`；於 LINE 後台設 webhook URL。回退：停容器即可，無外部副作用。

## Open Questions

- 3 箱以上運費費率（已決：保留可設定，未設定 fallback 請洽客服）。
- 芒果品種/顯示名稱（非 blocker）。
- 匯款帳號（後補，先顯示請洽客服）。
- MVP 是否含 LLM fallback 或純模板先上線（影響 Build 排序，見 tasks 標註）。
