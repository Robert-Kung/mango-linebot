from __future__ import annotations

import logging

from linebot.v3.messaging import (
    ApiClient,
    Configuration,
    MessagingApi,
    PushMessageRequest,
    ReplyMessageRequest,
)

from .messages import OutgoingMessage

log = logging.getLogger(__name__)


class LineClient:
    """line-bot-sdk v3 的薄包裝：reply / push。只做 I/O，不含業務邏輯。"""

    def __init__(self, access_token: str):
        self._config = Configuration(access_token=access_token)

    def reply(self, reply_token: str, messages: list[OutgoingMessage]) -> None:
        payload = {
            "replyToken": reply_token,
            "messages": [m.to_line_dict() for m in messages],
        }
        with ApiClient(self._config) as api_client:
            MessagingApi(api_client).reply_message(
                ReplyMessageRequest.from_dict(payload)
            )

    def get_display_name(self, user_id: str) -> str:
        """查 LINE 顯示名稱（供人工對帳/出貨辨識帳號）。失敗回空字串、不擋成單。"""
        try:
            with ApiClient(self._config) as api_client:
                return MessagingApi(api_client).get_profile(user_id).display_name or ""
        except Exception:  # noqa: BLE001
            log.warning("查 LINE profile 失敗：%s", user_id)
            return ""

    def push(self, to: str, messages: list[OutgoingMessage]) -> None:
        """主動推播。失敗拋出例外，由呼叫端決定是否補送（出貨通知 idempotency 依賴此）。"""
        payload = {"to": to, "messages": [m.to_line_dict() for m in messages]}
        with ApiClient(self._config) as api_client:
            MessagingApi(api_client).push_message(
                PushMessageRequest.from_dict(payload)
            )
