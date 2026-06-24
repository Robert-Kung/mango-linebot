# Eng Review — mango-groupbuy-mvp（2026-06-24）

/ plan-eng-review，含獨立 outside voice。本檔為 review 產物，決策已折回 proposal/design/specs/tasks。

## What already exists（可重用）
- 全新專案，無既有碼可重用。技術選型全為 [Layer 1] 成熟方案（FastAPI / line-bot-sdk / SQLite / gspread / Cloudflare Tunnel），未浪費 innovation token。唯一新穎元件＝LLM fallback，已隔離到 Phase 2、不在成單路徑。

## NOT in scope（已考慮、明確延後）
- **LLM 自由文字解析** → Phase 2（tasks §11）。純模板先上線，零 API 成本、先驗證使用率。
- **即時庫存/超賣鎖** → 對外公開才需要；小團購不做。
- **LINE Pay 線上付款** → 先轉帳回報。
- **後台管理介面** → 先用 Google 試算表共編。
- **多收件地址拆單** → 一單一地址，多地址分開下單。
- **Apps Script onEdit 推送** → 先 poll；poll 延遲/配額成問題再換（design 已記）。

## 已折回規格的決策（5 項，全採納）
1. 出貨通知 idempotency（`shipped_notified_at`，push 成功才寫標記）— sheets-sync spec。
2. Sheets 欄位級擁有權 + 依 order_id 比對（容忍排序/插列，永不覆寫團隊欄）— sheets-sync spec。
3. 對帳以 order_id 為鍵、金額 sanity check — payment-reporting spec。
4. 下單一次性 confirm token（擋雙擊 + LINE 逾時重送）— order-conversation spec。
5. 3/4/5+ 箱費率上線前必補 + 多 SKU 併箱規則 — product-pricing spec + docs/05 §B。
6. 對外通道先行（tunnel + 200 stub 在 task 1）— tasks §1。

## Failure modes（每條新 codepath 一個真實故障）
| Codepath | 故障 | 有測試? | 有錯誤處理? | 使用者可見? |
|---|---|---|---|---|
| 出貨通知 push | LINE push 失敗 | ✅ 7.3 補送 | ✅ 標記未寫即重試 | 修正後不再靜默漏送 |
| Sheets poll | 列被排序/插入 | ✅ 6.4 | ✅ 依 order_id | 不誤觸他筆 |
| 確認成單 | 雙擊/逾時重送 | ✅ 5.5 | ✅ 一次性 token | 只成立一筆 |
| 運費試算 | 箱數超設定上限 | ✅ 2.2 | ✅ fallback 請洽客服 | 明確提示，不出錯價 |
| 轉帳回報 | 金額與訂單不符 | ✅ 7.1 | ✅ 標記待確認 | 不靜默通過 |
| webhook | 偽造簽章 | ✅ 4.1 | ✅ 400 | — |

**Critical gaps 修正後：0。** 原本「出貨通知靜默漏送」已由 Finding 1 補上。

## 平行化（worktree lanes）
| Step | 模組 | 依賴 |
|---|---|---|
| Domain (§2) | domain/ | — |
| DB (§3) | adapters/db | §2 model |
| LINE 接入 (§4) | adapters/line | §1 |
| Sheets (§6) | adapters/sheets | §3 |

- **Lane A**：§2 → §3 → §5/§7（核心，順序，共用 domain/db）
- **Lane B**：§4 LINE adapter（獨立，可並行）
- **Lane C**：§6 Sheets adapter（依 §3 完成後可並行於 §5）
- 執行：先 §1 骨架+tunnel；A 與 B 並行；§3 完成後 C 併入。§5/§7 在 A 尾段整合。

## Implementation Tasks（由本次發現衍生）
- [ ] **T1 (P1, human ~3h / CC ~20min)** — sheets-sync — 出貨通知 idempotency（shipped_notified_at + 補送/不重送測試）
- [ ] **T2 (P1, human ~3h / CC ~20min)** — sheets-sync — 欄位級擁有權 + order_id 鍵同步（append-only、容忍排序/插列）
- [ ] **T3 (P1, human ~2h / CC ~15min)** — order-conversation — 一次性 confirm token 原子成單
- [ ] **T4 (P2, human ~2h / CC ~15min)** — payment-reporting — order_id 對帳 + 金額 sanity check
- [ ] **T5 (P2, human ~1h / CC ~10min)** — deploy — tunnel + 200 stub 前移至 task 1，確認 Cloudflare 網域
- [ ] **T6 (P1, blocker, human ~5min)** — config — 向賣家取 3/4/5+ 箱費率 + 併箱規則並寫入設定

## GSTACK REVIEW REPORT

| Review | Trigger | Why | Runs | Status | Findings |
|--------|---------|-----|------|--------|----------|
| CEO Review | `/plan-ceo-review` | Scope & strategy | 0 | — | — |
| Codex Review | `/codex review` | Independent 2nd opinion | 0 | not installed | — |
| Eng Review | `/plan-eng-review` | Architecture & tests (required) | 1 | clean | 2 arch + 3 outside-voice folded, 0 critical gaps remaining |
| Design Review | `/plan-design-review` | UI/UX gaps | 0 | — | — |
| DX Review | `/plan-devex-review` | Developer experience gaps | 0 | — | — |

- **CROSS-MODEL:** Outside voice (Claude subagent, Codex unavailable) agreed on row-identity + idempotency + LLM-cut; disagreed on 末五碼 semantics (I hold it's payer-account, usually unique) but its order_id-keyed fix adopted anyway. Its "cut the Sheet entirely" rejected — 人力共編出貨 is a stated product requirement; hardened instead.
- **VERDICT:** ENG CLEARED — ready to implement. All 6 surfaced decisions accepted and folded into specs/tasks; openspec `--strict` passes.

NO UNRESOLVED DECISIONS
