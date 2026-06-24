from __future__ import annotations

import logging

from adapters.line import messages as M

log = logging.getLogger(__name__)

WELCOME = (
    "🥭 歡迎來到芒果團購！\n"
    "輸入「下單」開始選購，「價目表」看價格，「查訂單」看你的訂單，"
    "「回報」回報轉帳。"
)


class Dispatcher:
    """把 LINE webhook 事件分派到對話/付款服務，並以 reply token 回覆。"""

    def __init__(self, conversation, line_client):
        self.conversation = conversation
        self.line = line_client

    def compute_reply(self, event: dict) -> list:
        """純計算：事件 → 回覆訊息清單（不送出，供測試）。"""
        etype = event.get("type")
        if etype == "follow":
            return [M.TextMessage(WELCOME)]
        source = event.get("source", {})
        user_id = source.get("userId")
        if not user_id:
            return []
        if etype == "message" and event.get("message", {}).get("type") == "text":
            return self.conversation.handle_text(user_id, event["message"]["text"])
        if etype == "postback":
            return self.conversation.handle_postback(user_id, event["postback"]["data"])
        return []

    def process_event(self, event: dict) -> None:
        """背景處理：計算回覆並透過 reply token 送出。"""
        try:
            messages = self.compute_reply(event)
            reply_token = event.get("replyToken")
            if messages and reply_token:
                self.line.reply(reply_token, messages)
        except Exception:  # noqa: BLE001 — 單一事件失敗不應拖垮 webhook
            log.exception("處理 LINE 事件失敗：%s", event.get("type"))
