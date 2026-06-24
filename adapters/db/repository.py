from __future__ import annotations

from typing import Protocol

from domain.order import Order
from domain.status import OrderStatus


class OrderRepository(Protocol):
    """訂單儲存介面。實作須保證 create_order 的 order_id 產生與寫入為原子操作。"""

    def create_order(self, order: Order) -> Order: ...

    def get_order(self, order_id: str) -> Order | None: ...

    def list_orders_by_user(self, line_user_id: str) -> list[Order]: ...

    def list_pending_payment(self, line_user_id: str) -> list[Order]: ...

    def update_status(self, order_id: str, status: OrderStatus) -> Order: ...

    def update_fields(self, order_id: str, **fields) -> Order: ...

    def list_by_status(self, status: OrderStatus) -> list[Order]: ...

    def mark_shipped_notified(self, order_id: str, when: str) -> None:
        """僅在 shipped_notified_at 仍為空時寫入；回傳是否成功取得通知權（防重送）。"""
        ...


class SessionRepository(Protocol):
    """對話 session 儲存介面（每 LINE user 一筆）。"""

    def get_session(self, line_user_id: str) -> dict | None: ...

    def save_session(self, line_user_id: str, step: str, draft: dict) -> None: ...

    def clear_session(self, line_user_id: str) -> None: ...

    def purge_expired(self, older_than_iso: str) -> int: ...

    def consume_session_token(self, line_user_id: str, token: str) -> dict | None:
        """原子消費一次性 confirm token；相符回草稿並清 session，否則 None。"""
        ...
