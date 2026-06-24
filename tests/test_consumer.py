"""§8 消費者自助：查自己訂單、取消待付款、不可取消已出貨、不洩漏他人。"""
from adapters.line.messages import pb
from domain.order import Order, OrderItem
from domain.status import OrderStatus
from services.order_service import CancelNotAllowed


def _seed(repo, user, status=OrderStatus.PENDING_PAYMENT):
    o = repo.create_order(
        Order(
            order_id="",
            line_user_id=user,
            customer_name="某人",
            phone="0912000000",
            address="台北市",
            items=[OrderItem("5JIN_12", "5斤禮盒裝", "12粒裝", 1, 380)],
            shipping_fee=150,
            total=530,
        )
    )
    if status == OrderStatus.SHIPPED:
        repo.update_status(o.order_id, OrderStatus.PAID_REPORTED)
        repo.update_status(o.order_id, OrderStatus.SHIPPED)
    return repo.get_order(o.order_id)


def test_query_only_returns_own(services):
    conv, repo = services["conversation"], services["repo"]
    _seed(repo, "U1")
    _seed(repo, "U2")
    out = conv.handle_text("U1", "查訂單")
    text = out[0].text
    assert "M" in text
    # U1 的查詢不應含 U2 的訂單
    u2_order = repo.list_orders_by_user("U2")[0]
    assert u2_order.order_id not in text


def test_cancel_pending(services):
    conv, repo, orders = services["conversation"], services["repo"], services["orders"]
    o = _seed(repo, "U1")
    out = conv.handle_text("U1", f"取消 {o.order_id}")
    assert "已取消" in out[0].text
    assert repo.get_order(o.order_id).status == OrderStatus.CANCELLED


def test_cannot_cancel_shipped(services):
    conv, repo = services["conversation"], services["repo"]
    o = _seed(repo, "U1", status=OrderStatus.SHIPPED)
    out = conv.handle_text("U1", f"取消 {o.order_id}")
    assert "無法" in out[0].text or "客服" in out[0].text
    assert repo.get_order(o.order_id).status == OrderStatus.SHIPPED


def test_cannot_cancel_others_order(services):
    orders, repo = services["orders"], services["repo"]
    o = _seed(repo, "U2")
    import pytest

    with pytest.raises(KeyError):
        orders.cancel(o.order_id, "U1")  # 非本人


def test_price_list_command(services):
    out = services["conversation"].handle_text("U1", "價目表")
    assert "價目表" in out[0].text
