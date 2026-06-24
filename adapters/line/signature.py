from __future__ import annotations

import base64
import hashlib
import hmac


def verify_signature(body: bytes, signature: str | None, channel_secret: str) -> bool:
    """驗證 LINE `X-Line-Signature`：HMAC-SHA256(secret, body) 的 base64。

    以 constant-time 比較避免時序側信道。簽章缺失或不符回 False。
    """
    if not signature or not channel_secret:
        return False
    digest = hmac.new(channel_secret.encode("utf-8"), body, hashlib.sha256).digest()
    expected = base64.b64encode(digest).decode("utf-8")
    return hmac.compare_digest(expected, signature)
