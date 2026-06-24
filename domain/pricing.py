from __future__ import annotations

from dataclasses import dataclass

from .order import OrderItem
from .product import Catalog


@dataclass(frozen=True)
class Quote:
    items: list[OrderItem]
    items_subtotal: int
    boxes: int
    shipping_fee: int
    total: int


def boxes_of(items: list[OrderItem]) -> int:
    """同址總箱數 = 明細數量總和（每 SKU qty 1 = 1 箱）。"""
    return sum(i.qty for i in items)


def quote_order(items: list[OrderItem], catalog: Catalog) -> Quote:
    """依目錄與運費規則試算一張訂單的小計、運費、總額。"""
    items_subtotal = sum(i.subtotal for i in items)
    boxes = boxes_of(items)
    shipping_fee = catalog.shipping.fee_for_boxes(boxes)
    return Quote(
        items=list(items),
        items_subtotal=items_subtotal,
        boxes=boxes,
        shipping_fee=shipping_fee,
        total=items_subtotal + shipping_fee,
    )


def build_item(catalog: Catalog, sku: str, qty: int) -> OrderItem:
    product = catalog.require(sku)
    return OrderItem(
        sku=product.sku,
        spec=product.spec,
        grade=product.grade,
        qty=qty,
        unit_price=product.price,
    )
