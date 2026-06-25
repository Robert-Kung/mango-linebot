from __future__ import annotations

import logging

from domain.status import SHEET_STATUS_TO_ENUM, OrderStatus, can_transition

from .columns import (
    COL_INDEX,
    HEADERS,
    PICKING_HEADERS,
    PICKING_WS_NAME,
    build_picking_rows,
    order_to_row,
)

log = logging.getLogger(__name__)


def apply_row(repo, notifier, order_id: str, status_label: str, tracking_no: str) -> str | None:
    """依試算表單列（order_id + 狀態 + 物流單號）回寫 DB / 觸發通知。

    一律以 order_id 比對（容忍排序/插列）；查無訂單或無效狀態略過，不誤觸他筆。
    純函式（注入 repo / notifier），可離線測試。
    """
    if not order_id:
        return None
    order = repo.get_order(order_id)
    if order is None:
        return None  # 不誤觸他筆

    label = (status_label or "").strip()
    if not label:
        return None
    enum = SHEET_STATUS_TO_ENUM.get(label)
    if enum is None:
        log.warning("試算表狀態無效值，略過：order=%s value=%r", order_id, label)
        return None

    if enum == OrderStatus.SHIPPED:
        return notifier.handle_shipped(order, (tracking_no or "").strip() or None)

    if enum in (OrderStatus.PAID, OrderStatus.DONE, OrderStatus.CANCELLED):
        if order.status != enum and can_transition(order.status, enum):
            repo.update_status(order_id, enum)
            return enum.value
    return None


class SheetsSync:
    """gspread 實作：append 訂單、更新回報欄、poll 團隊欄回讀。僅 I/O。"""

    def __init__(self, service_account_file: str, sheet_id: str, worksheet: int = 0):
        import gspread
        from google.oauth2.service_account import Credentials

        scopes = ["https://www.googleapis.com/auth/spreadsheets"]
        creds = Credentials.from_service_account_file(service_account_file, scopes=scopes)
        self._gc = gspread.authorize(creds)
        self._sh = self._gc.open_by_key(sheet_id)
        self._ws = self._sh.get_worksheet(worksheet)
        self._ensure_header()

    def _ensure_header(self) -> None:
        existing = self._ws.row_values(1)
        if existing[: len(HEADERS)] != HEADERS:
            self._ws.update([HEADERS], "A1")

    def _find_row(self, order_id: str) -> int | None:
        cell = self._ws.find(order_id, in_column=COL_INDEX["訂單編號"] + 1)
        return cell.row if cell else None

    def append_order(self, order) -> None:
        """成立後 append 新列（只寫系統欄 + 狀態初值），不整列重寫既有列。

        RAW 輸入：字串不被解析，保留電話前導 0；數字欄（運費/總額）仍為數字。
        """
        self._ws.append_row(order_to_row(order), value_input_option="RAW")

    def update_payment_cells(self, order_id: str, last5: str, amount: int, note: str) -> None:
        """只更新系統擁有的回報欄（末五碼/回報金額/系統備註），不碰團隊欄。"""
        row = self._find_row(order_id)
        if row is None:
            log.warning("試算表查無訂單列，略過回報寫入：%s", order_id)
            return
        self._set_cell(row, "末五碼", str(last5))  # RAW 保留前導 0
        self._set_cell(row, "回報金額", amount)
        if note:
            self._set_cell(row, "系統備註", note)

    def _set_cell(self, row: int, header: str, value) -> None:
        from gspread.utils import rowcol_to_a1

        a1 = rowcol_to_a1(row, COL_INDEX[header] + 1)
        self._ws.update([[value]], a1, value_input_option="RAW")

    def _read_tab_values(self, name: str) -> list[list[str]]:
        return self._sh.worksheet(name).get_all_values()

    def _get_or_create_ws(self, name: str, rows: int, cols: int):
        """取分頁，不存在則建立；建立撞名（已存在）則回既有，避免 race/重入。"""
        import gspread

        try:
            return self._sh.worksheet(name)
        except gspread.WorksheetNotFound:
            try:
                return self._sh.add_worksheet(title=name, rows=rows, cols=cols)
            except gspread.exceptions.APIError:
                return self._sh.worksheet(name)

    def read_products_rows(self) -> list[dict]:
        """讀「商品」分頁 → 每列 dict（SKU/規格/粒數/單價/上架）。分頁不存在則拋 WorksheetNotFound。"""
        from .columns import PRODUCTS_WS_NAME

        values = self._read_tab_values(PRODUCTS_WS_NAME)
        if len(values) < 2:
            return []
        header = values[0]
        idx = {h: i for i, h in enumerate(header)}
        rows = []
        for r in values[1:]:
            if not any(c.strip() for c in r):
                continue
            rows.append({h: (r[i] if i < len(r) else "") for h, i in idx.items()})
        return rows

    def read_settings_kv(self) -> dict:
        """讀「設定」分頁 → key→value dict。分頁不存在則拋 WorksheetNotFound。"""
        from .columns import SETTINGS_WS_NAME

        values = self._read_tab_values(SETTINGS_WS_NAME)
        kv = {}
        for r in values[1:]:
            if len(r) >= 2 and r[0].strip():
                kv[r[0].strip()] = r[1].strip()
        return kv

    def write_system_status(self, kv: dict) -> None:
        """整頁重寫「系統狀態」分頁（系統全擁有）。"""
        from .columns import SYSTEM_HEADERS, SYSTEM_WS_NAME

        try:
            ws = self._sh.worksheet(SYSTEM_WS_NAME)
        except Exception:  # noqa: BLE001
            ws = self._sh.add_worksheet(title=SYSTEM_WS_NAME, rows=20, cols=2)
        rows = [SYSTEM_HEADERS] + [[k, str(v)] for k, v in kv.items()]
        ws.clear()
        ws.update(rows, "A1", value_input_option="RAW")

    def rebuild_picking_sheet(self, orders) -> None:
        """整頁重建「揀貨表」分頁（衍生彙總，系統全擁有）。內容無變動則略過寫入（省配額）。"""
        rows = build_picking_rows(orders)
        sig = repr(rows)
        if sig == getattr(self, "_last_picking_sig", None):
            return  # 與上輪相同 → 不重寫
        ws = self._get_or_create_ws(PICKING_WS_NAME, max(len(rows) + 5, 20), len(PICKING_HEADERS))
        ws.clear()
        ws.update(rows, "A1", value_input_option="RAW")
        self._last_picking_sig = sig

    def rebuild_pending_ship_sheet(self, orders) -> None:
        """整頁重建「待出貨清單」分頁（系統全擁有）。無變動則略過寫入（省配額）。"""
        from .columns import (
            PENDING_SHIP_HEADERS,
            PENDING_SHIP_WS_NAME,
            build_pending_ship_rows,
        )

        rows = build_pending_ship_rows(orders)
        sig = repr(rows)
        if sig == getattr(self, "_last_pending_sig", None):
            return
        ws = self._get_or_create_ws(
            PENDING_SHIP_WS_NAME, max(len(rows) + 5, 20), len(PENDING_SHIP_HEADERS)
        )
        ws.clear()
        ws.update(rows, "A1", value_input_option="RAW")
        self._last_pending_sig = sig

    def poll_and_apply(self, repo, notifier) -> int:
        """讀全部列，依 order_id 回寫 DB / 觸發出貨通知。回傳處理筆數。

        用 get_all_values + 依表頭定位欄（避開 get_all_records 對中文表名的範圍解析雷）。
        """
        values = self._ws.get_all_values()
        if len(values) < 2:
            return 0
        idx = {h: i for i, h in enumerate(values[0])}

        def cell(row: list, name: str) -> str:
            i = idx.get(name)
            return row[i] if i is not None and i < len(row) else ""

        applied = 0
        for row in values[1:]:
            action = apply_row(
                repo,
                notifier,
                cell(row, "訂單編號").strip(),
                cell(row, "狀態"),
                cell(row, "物流單號"),
            )
            if action:
                applied += 1
        return applied
