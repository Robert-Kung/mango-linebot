from domain.order import Order, OrderItem
from domain.pricing import build_item, quote_order
from domain.status import OrderStatus


def test_item_subtotal():
    item = OrderItem(sku="10JIN_18", spec="10斤箱裝", grade="18粒裝", qty=2, unit_price=950)
    assert item.subtotal == 1900


def test_order_totals(catalog):
    items = [build_item(catalog, "10JIN_18", 1), build_item(catalog, "5JIN_12", 1)]
    q = quote_order(items, catalog)
    order = Order(
        order_id="M260624-001",
        line_user_id="U1",
        customer_name="王小明",
        phone="0912000000",
        address="台北市信義區",
        items=items,
        shipping_fee=q.shipping_fee,
        total=q.total,
    )
    assert order.items_subtotal == 950 + 380
    assert order.boxes == 2
    assert order.total == 950 + 380 + 250
    assert order.status == OrderStatus.PENDING_PAYMENT
