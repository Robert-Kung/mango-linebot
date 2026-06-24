from __future__ import annotations

from enum import Enum


class OrderStatus(str, Enum):
    DRAFT = "draft"
    PENDING_PAYMENT = "pending_payment"
    PAID_REPORTED = "paid_reported"
    PAID = "paid"
    SHIPPED = "shipped"
    DONE = "done"
    CANCELLED = "cancelled"


# 合法流轉：draft → pending_payment → paid_reported → paid → shipped → done，任意非終態可 cancelled。
_ALLOWED: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.DRAFT: {OrderStatus.PENDING_PAYMENT, OrderStatus.CANCELLED},
    OrderStatus.PENDING_PAYMENT: {OrderStatus.PAID_REPORTED, OrderStatus.PAID, OrderStatus.CANCELLED},
    OrderStatus.PAID_REPORTED: {
        OrderStatus.PAID,
        OrderStatus.SHIPPED,  # 團隊線下確認收款後直接於試算表標記已出貨
        OrderStatus.PENDING_PAYMENT,
        OrderStatus.CANCELLED,
    },
    OrderStatus.PAID: {OrderStatus.SHIPPED, OrderStatus.CANCELLED},
    OrderStatus.SHIPPED: {OrderStatus.DONE},
    OrderStatus.DONE: set(),
    OrderStatus.CANCELLED: set(),
}


class IllegalTransition(Exception):
    def __init__(self, src: OrderStatus, dst: OrderStatus):
        super().__init__(f"非法狀態流轉：{src.value} → {dst.value}")
        self.src = src
        self.dst = dst


def can_transition(src: OrderStatus, dst: OrderStatus) -> bool:
    return dst in _ALLOWED.get(src, set())


def assert_transition(src: OrderStatus, dst: OrderStatus) -> None:
    if not can_transition(src, dst):
        raise IllegalTransition(src, dst)


STATUS_LABELS_ZH: dict[OrderStatus, str] = {
    OrderStatus.DRAFT: "草稿",
    OrderStatus.PENDING_PAYMENT: "待付款",
    OrderStatus.PAID_REPORTED: "已回報",
    OrderStatus.PAID: "已對帳",
    OrderStatus.SHIPPED: "已出貨",
    OrderStatus.DONE: "已完成",
    OrderStatus.CANCELLED: "取消",
}

# 試算表「狀態」下拉值（團隊用中文操作）↔ DB enum
SHEET_STATUS_TO_ENUM: dict[str, OrderStatus] = {
    "待付款": OrderStatus.PENDING_PAYMENT,
    "已回報": OrderStatus.PAID_REPORTED,
    "已對帳": OrderStatus.PAID,
    "已出貨": OrderStatus.SHIPPED,
    "已完成": OrderStatus.DONE,
    "取消": OrderStatus.CANCELLED,
}
