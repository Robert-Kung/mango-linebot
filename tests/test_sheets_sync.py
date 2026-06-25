"""Sheets 同步的純邏輯測試（不需 gspread/網路）：欄位擁有權 + apply_row 依 order_id。"""
from adapters.sheets.columns import COL_INDEX, TEAM_OWNED, order_to_row
from adapters.sheets.sheets_sync import apply_row
from domain.order import Order, OrderItem
from domain.status import OrderStatus


def _order(order_id="M260624-001", status=OrderStatus.PENDING_PAYMENT):
    return Order(
        order_id=order_id,
        line_user_id="U1",
        customer_name="王小明",
        phone="0912000000",
        address="台北市",
        items=[OrderItem("10JIN_18", "10斤箱裝", "18粒裝", 1, 950)],
        shipping_fee=150,
        total=1100,
        status=status,
        created_at="2026-06-24T10:00:00+08:00",
    )


def test_order_to_row_team_cols_blank_except_status():
    row = order_to_row(_order())
    assert row[COL_INDEX["訂單編號"]] == "M260624-001"
    assert row[COL_INDEX["物流單號"]] == ""   # 團隊欄留空
    assert row[COL_INDEX["備註"]] == ""        # 團隊欄留空
    assert row[COL_INDEX["狀態"]] == "待付款"  # 僅狀態給初值


def test_team_owned_set():
    assert TEAM_OWNED == {"狀態", "物流單號", "備註"}


class FakeRepo:
    def __init__(self, orders):
        self.orders = {o.order_id: o for o in orders}
        self.transitions = []

    def get_order(self, oid):
        return self.orders.get(oid)

    def update_status(self, oid, status):
        self.orders[oid].status = status
        self.transitions.append((oid, status))
        return self.orders[oid]


class FakeNotifier:
    def __init__(self):
        self.shipped = []

    def handle_shipped(self, order, tracking):
        self.shipped.append((order.order_id, tracking))
        return "notified"


def test_apply_row_paid_by_order_id():
    o = _order(status=OrderStatus.PAID_REPORTED)
    repo = FakeRepo([o])
    action = apply_row(repo, FakeNotifier(), o.order_id, "已對帳", "")
    assert action == "paid"
    assert repo.orders[o.order_id].status == OrderStatus.PAID


def test_apply_row_unknown_order_skipped():
    repo = FakeRepo([_order()])
    action = apply_row(repo, FakeNotifier(), "M999999-001", "已對帳", "")
    assert action is None
    assert repo.transitions == []  # 不誤觸他筆


def test_apply_row_invalid_status_skipped():
    o = _order()
    repo = FakeRepo([o])
    action = apply_row(repo, FakeNotifier(), o.order_id, "亂打的值", "")
    assert action is None
    assert repo.transitions == []


def test_picking_aggregation():
    from adapters.sheets.columns import build_picking_rows

    orders = [
        _order("M260624-001", status=OrderStatus.PENDING_PAYMENT),  # 10JIN_18 ×1
        _order("M260624-002", status=OrderStatus.PAID),             # 10JIN_18 ×1
        _order("M260624-003", status=OrderStatus.SHIPPED),          # 已出貨 → 不計
    ]
    rows = build_picking_rows(orders)
    assert rows[0] == ["規格", "粒數", "待出貨總箱數", "訂單數"]
    body = rows[1:-1]
    assert body == [["10斤箱裝", "18粒裝", 2, 2]]  # 兩筆未出貨各1箱
    assert rows[-1] == ["總計", "", 2, ""]


def test_pending_ship_rows():
    from adapters.sheets.columns import build_pending_ship_rows

    orders = [
        _order("M260624-001", status=OrderStatus.PAID),        # 待出貨
        _order("M260624-002", status=OrderStatus.SHIPPED),     # 已出貨 → 不列
    ]
    rows = build_pending_ship_rows(orders)
    assert rows[0] == ["訂單編號", "收件人", "電話", "品項明細", "箱數", "狀態"]
    body = rows[1:]
    assert len(body) == 1
    assert body[0][0] == "M260624-001"
    assert body[0][2] == "0912000000"   # 電話字串保留
    assert "10斤箱裝 18粒裝×1" in body[0][3]


def test_order_to_row_has_line_name():
    from adapters.sheets.columns import COL_INDEX, order_to_row

    o = _order()
    o.line_display_name = "芒果阿明"
    row = order_to_row(o)
    assert row[COL_INDEX["LINE名稱"]] == "芒果阿明"


def test_apply_row_shipped_delegates_to_notifier():
    o = _order(status=OrderStatus.PAID)
    notifier = FakeNotifier()
    apply_row(FakeRepo([o]), notifier, o.order_id, "已出貨", "TW123456")
    assert notifier.shipped == [(o.order_id, "TW123456")]
