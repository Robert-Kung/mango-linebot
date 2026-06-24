from __future__ import annotations

import logging
from datetime import datetime

from adapters.db.order_id import TZ
from adapters.line import messages as M
from domain.status import OrderStatus, can_transition

log = logging.getLogger(__name__)


class ShippingNotifier:
    """出貨通知 idempotency：每筆最多送一次，push 成功後才寫 shipped_notified_at。"""

    def __init__(self, repo, sheets_sync, line_client):
        self.repo = repo
        self.sheets = sheets_sync
        self.line = line_client

    def handle_shipped(self, order, tracking_no: str | None) -> str | None:
        order = self.repo.get_order(order.order_id) or order
        if order.shipped_notified_at:
            return None  # 已通知，不重送

        if tracking_no and order.tracking_no != tracking_no:
            order = self.repo.update_fields(order.order_id, tracking_no=tracking_no)
        if order.status != OrderStatus.SHIPPED:
            if can_transition(order.status, OrderStatus.SHIPPED):
                order = self.repo.update_status(order.order_id, OrderStatus.SHIPPED)
            else:
                log.warning("訂單 %s 狀態 %s 無法轉 shipped，略過通知",
                            order.order_id, order.status.value)
                return None

        tn = order.tracking_no or tracking_no or ""
        text = (
            f"🥭 您的訂單 {order.order_id} 已出貨！\n"
            f"物流單號：{tn}\n預計 1-2 日到貨，請留意收件。"
        )
        try:
            self.line.push(order.line_user_id, [M.TextMessage(text)])
        except Exception:  # noqa: BLE001 — push 失敗：不寫標記，下輪 poll 補送
            log.exception("出貨通知 push 失敗，下輪補送：%s", order.order_id)
            return None

        # push 成功才寫標記（防重送的關鍵順序）
        self.repo.mark_shipped_notified(
            order.order_id, datetime.now(TZ).isoformat(timespec="seconds")
        )
        return "notified"
