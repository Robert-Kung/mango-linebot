from domain.order import Order, OrderItem
from domain.status import OrderStatus
from services.shipping_notify import ShippingNotifier


def _seed(repo, status=OrderStatus.PAID):
    o = repo.create_order(
        Order(
            order_id="",
            line_user_id="U1",
            customer_name="王小明",
            phone="0912000000",
            address="台北市",
            items=[OrderItem("10JIN_18", "10斤箱裝", "18粒裝", 1, 950)],
            shipping_fee=150,
            total=1100,
            status=OrderStatus.PENDING_PAYMENT,
        )
    )
    # 推到目標狀態
    if status != OrderStatus.PENDING_PAYMENT:
        repo.update_status(o.order_id, OrderStatus.PAID_REPORTED)
        if status in (OrderStatus.PAID,):
            repo.update_status(o.order_id, OrderStatus.PAID)
    return repo.get_order(o.order_id)


def test_first_notification_sends_and_marks(repo, line):
    o = _seed(repo)
    notifier = ShippingNotifier(repo, sheets_sync=None, line_client=line)
    result = notifier.handle_shipped(o, "TW123456")
    assert result == "notified"
    assert len(line.pushes) == 1
    got = repo.get_order(o.order_id)
    assert got.status == OrderStatus.SHIPPED
    assert got.tracking_no == "TW123456"
    assert got.shipped_notified_at is not None


def test_push_fail_does_not_mark_then_retries(repo, line):
    o = _seed(repo)
    notifier = ShippingNotifier(repo, sheets_sync=None, line_client=line)
    line.push_should_fail = True
    assert notifier.handle_shipped(o, "TW1") is None
    assert repo.get_order(o.order_id).shipped_notified_at is None  # 未標記 → 可補送
    # 下一輪 poll：push 恢復
    line.push_should_fail = False
    assert notifier.handle_shipped(repo.get_order(o.order_id), "TW1") == "notified"
    assert repo.get_order(o.order_id).shipped_notified_at is not None


def test_already_notified_not_resent(repo, line):
    o = _seed(repo)
    notifier = ShippingNotifier(repo, sheets_sync=None, line_client=line)
    notifier.handle_shipped(o, "TW1")
    assert len(line.pushes) == 1
    # 再次掃到同一筆已出貨 → 不重送
    assert notifier.handle_shipped(repo.get_order(o.order_id), "TW1") is None
    assert len(line.pushes) == 1
