from __future__ import annotations

from domain.order import Order
from domain.status import STATUS_LABELS_ZH, OrderStatus

# 試算表欄位順序。order_id 為鎖定鍵欄（第 1 欄），比對一律依它而非列位置。
# 明細拆成「規格/粒數/數量」三欄，多品項時各欄以換行對齊（同一列第 N 行對應同一品項）。
HEADERS = [
    "訂單編號",   # 0  鍵
    "建立時間",   # 1
    "LINE名稱",   # 2  下單者 LINE 顯示名稱（人工對帳/出貨辨識帳號）
    "姓名",       # 3  收件人
    "電話",       # 4
    "地址",       # 5
    "配送",       # 6
    "規格",       # 7  斤數規格（多品項換行）
    "粒數",       # 8  粒數分級（多品項換行）
    "數量",       # 9  箱數（多品項換行）
    "運費",       # 10
    "總額",       # 11
    "末五碼",     # 12  系統（消費者回報）
    "回報金額",   # 13  系統（消費者回報）
    "系統備註",   # 14  系統
    "狀態",       # 15  ★團隊擁有（下拉）
    "物流單號",   # 16  ★團隊擁有
    "備註",       # 17  ★團隊擁有
]

KEY_COL = "訂單編號"
TEAM_OWNED = {"狀態", "物流單號", "備註"}  # 系統永不覆寫
COL_INDEX = {name: i for i, name in enumerate(HEADERS)}

# 系統可寫（成立 append 或回報更新）的欄
SYSTEM_OWNED = [h for h in HEADERS if h not in TEAM_OWNED]


def order_to_row(order: Order) -> list:
    """成立時 append 的整列。團隊欄：狀態給初值，物流/備註留空待填。

    電話與數量以字串寫入（配合 RAW 輸入），保留電話前導 0。
    多品項時規格/粒數/數量各欄以換行對齊。
    """
    row = [""] * len(HEADERS)
    row[COL_INDEX["訂單編號"]] = order.order_id
    row[COL_INDEX["建立時間"]] = order.created_at or ""
    row[COL_INDEX["LINE名稱"]] = order.line_display_name
    row[COL_INDEX["姓名"]] = order.customer_name
    row[COL_INDEX["電話"]] = str(order.phone)
    row[COL_INDEX["地址"]] = order.address
    row[COL_INDEX["配送"]] = order.shipping_method
    row[COL_INDEX["規格"]] = "\n".join(i.spec for i in order.items)
    row[COL_INDEX["粒數"]] = "\n".join(i.grade for i in order.items)
    row[COL_INDEX["數量"]] = "\n".join(str(i.qty) for i in order.items)
    row[COL_INDEX["運費"]] = order.shipping_fee
    row[COL_INDEX["總額"]] = order.total
    row[COL_INDEX["狀態"]] = STATUS_LABELS_ZH[order.status]  # 初值，之後不覆寫
    return row


# ---- 揀貨表（衍生彙總，系統全擁有，每次整頁重建）----

PICKING_WS_NAME = "揀貨表"
PICKING_HEADERS = ["規格", "粒數", "待出貨總箱數", "訂單數"]

# 團隊擁有、系統唯讀的設定分頁
PRODUCTS_WS_NAME = "商品"
PRODUCTS_HEADERS = ["SKU", "規格", "粒數", "單價", "上架"]
SETTINGS_WS_NAME = "設定"
SETTINGS_HEADERS = ["項目", "值"]
SYSTEM_WS_NAME = "系統狀態"
SYSTEM_HEADERS = ["項目", "值"]
# 設定分頁的鍵
KEY_FEE_1 = "運費_1箱"
KEY_FEE_2PLUS = "運費_2箱以上"

# 尚未出貨、需揀貨的狀態
PICKING_STATUSES = {
    OrderStatus.PENDING_PAYMENT,
    OrderStatus.PAID_REPORTED,
    OrderStatus.PAID,
}


PENDING_SHIP_WS_NAME = "待出貨清單"
PENDING_SHIP_HEADERS = ["訂單編號", "收件人", "電話", "品項明細", "箱數", "狀態"]


def _items_text(order: Order) -> str:
    return "；".join(f"{i.display_name}×{i.qty}" for i in order.items)


def build_pending_ship_rows(orders: list[Order]) -> list[list]:
    """待出貨訂單，每筆一列供裝箱貼單核對（依建立時間）。"""
    rows = [list(PENDING_SHIP_HEADERS)]
    for o in orders:
        if o.status not in PICKING_STATUSES:
            continue
        rows.append([
            o.order_id, o.customer_name, str(o.phone),
            _items_text(o), o.boxes, STATUS_LABELS_ZH[o.status],
        ])
    return rows


def build_picking_rows(orders: list[Order]) -> list[list]:
    """彙總待出貨訂單的各 SKU 總箱數，供揀貨查詢。回傳含表頭與總計的列。"""
    agg: dict[tuple[str, str], dict] = {}
    for o in orders:
        if o.status not in PICKING_STATUSES:
            continue
        for it in o.items:
            key = (it.spec, it.grade)
            cell = agg.setdefault(key, {"qty": 0, "orders": set()})
            cell["qty"] += it.qty
            cell["orders"].add(o.order_id)

    rows = [list(PICKING_HEADERS)]
    total_qty = 0
    for (spec, grade) in sorted(agg):
        cell = agg[(spec, grade)]
        rows.append([spec, grade, cell["qty"], len(cell["orders"])])
        total_qty += cell["qty"]
    rows.append(["總計", "", total_qty, ""])
    return rows
