from __future__ import annotations

from dataclasses import dataclass, field, replace

from .status import OrderStatus


@dataclass(frozen=True)
class OrderItem:
    sku: str
    spec: str
    grade: str
    qty: int
    unit_price: int

    @property
    def subtotal(self) -> int:
        return self.unit_price * self.qty

    @property
    def display_name(self) -> str:
        return f"{self.spec} {self.grade}"


@dataclass
class Order:
    """成立後的訂單。DB 為真相來源；金額欄位於成立時固定。"""

    order_id: str
    line_user_id: str
    customer_name: str
    phone: str
    address: str
    items: list[OrderItem]
    shipping_fee: int
    total: int
    status: OrderStatus = OrderStatus.PENDING_PAYMENT
    shipping_method: str = "宅配"
    line_display_name: str = ""
    pay_last5: str | None = None
    pay_amount: int | None = None
    tracking_no: str | None = None
    note: str = ""
    shipped_notified_at: str | None = None
    created_at: str | None = None
    updated_at: str | None = None

    @property
    def boxes(self) -> int:
        return sum(i.qty for i in self.items)

    @property
    def items_subtotal(self) -> int:
        return sum(i.subtotal for i in self.items)
