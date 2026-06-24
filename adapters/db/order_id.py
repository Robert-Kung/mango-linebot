from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Taipei")


def make_order_id(date_str: str, seq: int) -> str:
    """訂單編號：`M{YYMMDD}-{NNN}`，可讀且當日唯一。對帳與同步主鍵。

    date_str: `YYMMDD`（如 `260624`）；seq: 當日序號（1-based）。
    """
    return f"M{date_str}-{seq:03d}"


def today_str(now: datetime | None = None) -> str:
    now = now or datetime.now(TZ)
    return now.strftime("%y%m%d")
