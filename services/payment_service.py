from __future__ import annotations

import re

from adapters.line import messages as M
from domain.status import OrderStatus

AWAIT_PAYMENT = "AWAIT_PAYMENT"
_ORDER_ID_RE = re.compile(r"M\d{6}-\d{3}")


class PaymentService:
    """轉帳回報（以 order_id 為對帳鍵，金額 sanity check，末五碼僅輔助）。"""

    def __init__(self, repo, bank_info_display: str = "請洽客服", sheets_sync=None):
        self.repo = repo
        self.bank_info_display = bank_info_display
        self.sheets = sheets_sync

    def is_awaiting(self, user_id: str) -> bool:
        sess = self.repo.get_session(user_id)
        return bool(sess and sess["step"] == AWAIT_PAYMENT)

    def begin_or_report(self, user_id: str, text: str) -> list:
        rest = text
        for w in ("付款回報", "轉帳回報", "我轉帳了", "回報"):
            if rest.startswith(w):
                rest = rest[len(w):].strip()
                break
        if self._has_payload(rest):
            return self._process(user_id, rest)
        self.repo.save_session(user_id, AWAIT_PAYMENT, {})
        return [
            M.TextMessage(
                "請提供轉帳資訊：末五碼 金額（若知道訂單編號請放最前）。\n"
                "例：M260624-001 12345 1100\n或：12345 1100"
            )
        ]

    def handle_report_input(self, user_id: str, text: str) -> list:
        return self._process(user_id, text)

    # ---- 內部 ----

    @staticmethod
    def _has_payload(rest: str) -> bool:
        return len(re.findall(r"\d+", _ORDER_ID_RE.sub("", rest))) >= 2

    def _process(self, user_id: str, text: str) -> list:
        order_id_m = _ORDER_ID_RE.search(text)
        nums = re.findall(r"\d+", _ORDER_ID_RE.sub("", text))
        if len(nums) < 2:
            return [M.TextMessage("請提供「末五碼 金額」兩個數字，例：12345 1100。")]
        last5, amount = nums[0][-5:], int(nums[1])

        # 決定目標訂單：優先 order_id，其次唯一待付款
        if order_id_m:
            order = self.repo.get_order(order_id_m.group(0))
            if order is None or order.line_user_id != user_id:
                return [M.TextMessage("查無此訂單編號，請確認後再回報。")]
        else:
            pend = self.repo.list_pending_payment(user_id)
            if not pend:
                self.repo.clear_session(user_id)
                return [M.TextMessage("查無待付款訂單。輸入「查訂單」可查看你的訂單狀態。")]
            if len(pend) > 1:
                lines = "\n".join(f"  {o.order_id}（${o.total}）" for o in pend)
                return [
                    M.TextMessage(
                        "你有多筆待付款訂單，請附上訂單編號再回報一次：\n" + lines
                    )
                ]
            order = pend[0]

        matched = amount == order.total
        note = order.note
        if not matched:
            flag = f"⚠️金額待確認(回報{amount}/應{order.total})"
            note = f"{note} {flag}".strip()
        self.repo.update_fields(order.order_id, pay_last5=last5, pay_amount=amount, note=note)
        if order.status == OrderStatus.PENDING_PAYMENT:
            self.repo.update_status(order.order_id, OrderStatus.PAID_REPORTED)
        self.repo.clear_session(user_id)

        if self.sheets:
            try:
                self.sheets.update_payment_cells(order.order_id, last5, amount, note)
            except Exception:  # noqa: BLE001 — Sheets 為鏡像，失敗不影響回報
                pass

        if matched:
            return [M.TextMessage(f"已收到訂單 {order.order_id} 的轉帳回報，待我們對帳，謝謝！")]
        return [
            M.TextMessage(
                f"已記錄訂單 {order.order_id} 的回報，但金額（${amount}）與應付（${order.total}）"
                "不符，我們會人工核對後與你確認。"
            )
        ]
