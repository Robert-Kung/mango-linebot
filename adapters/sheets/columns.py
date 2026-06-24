from __future__ import annotations

from domain.order import Order
from domain.status import STATUS_LABELS_ZH

# 試算表欄位順序。order_id 為鎖定鍵欄（第 1 欄），比對一律依它而非列位置。
# 明細拆成「規格/粒數/數量」三欄，多品項時各欄以換行對齊（同一列第 N 行對應同一品項）。
HEADERS = [
    "訂單編號",   # 0  鍵
    "建立時間",   # 1
    "姓名",       # 2
    "電話",       # 3
    "地址",       # 4
    "配送",       # 5
    "規格",       # 6  斤數規格（多品項換行）
    "粒數",       # 7  粒數分級（多品項換行）
    "數量",       # 8  箱數（多品項換行）
    "運費",       # 9
    "總額",       # 10
    "末五碼",     # 11  系統（消費者回報）
    "回報金額",   # 12  系統（消費者回報）
    "系統備註",   # 13  系統
    "狀態",       # 14  ★團隊擁有（下拉）
    "物流單號",   # 15  ★團隊擁有
    "備註",       # 16  ★團隊擁有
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
