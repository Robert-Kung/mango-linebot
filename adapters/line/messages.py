from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urlencode

from domain.order import OrderItem
from domain.product import Catalog
from domain.status import STATUS_LABELS_ZH, OrderStatus

# ---- 抽象外送訊息（service 產生，client 轉成 SDK 物件送出）----


@dataclass
class QuickButton:
    label: str
    data: str  # postback data，如 "act=spec&spec=10斤箱裝"


@dataclass
class TextMessage:
    text: str
    quick: list[QuickButton] = field(default_factory=list)

    def to_line_dict(self) -> dict:
        msg: dict = {"type": "text", "text": self.text}
        if self.quick:
            msg["quickReply"] = {
                "items": [
                    {
                        "type": "action",
                        "action": {
                            "type": "postback",
                            "label": b.label[:20],
                            "data": b.data,
                            "displayText": b.label,
                        },
                    }
                    for b in self.quick
                ]
            }
        return msg


@dataclass
class FlexMessage:
    alt_text: str
    bubble: dict

    def to_line_dict(self) -> dict:
        return {"type": "flex", "altText": self.alt_text, "contents": self.bubble}


OutgoingMessage = TextMessage | FlexMessage


def pb(**kwargs) -> str:
    return urlencode(kwargs)


# ---- 引導訊息 ----


def spec_quick_reply() -> TextMessage:
    return TextMessage(
        "🥭 請選擇規格：",
        [
            QuickButton("10斤箱裝", pb(act="spec", spec="10斤箱裝")),
            QuickButton("5斤禮盒裝", pb(act="spec", spec="5斤禮盒裝")),
        ],
    )


def grade_quick_reply(spec: str, catalog: Catalog) -> TextMessage:
    buttons = [
        QuickButton(f"{p.grade} ${p.price}", pb(act="grade", sku=p.sku))
        for p in catalog.by_spec(spec)
    ]
    return TextMessage(f"請選擇「{spec}」粒數級：", buttons)


def qty_quick_reply() -> TextMessage:
    return TextMessage(
        "數量（箱）？可點選或直接輸入數字：",
        [QuickButton(str(n), pb(act="qty", qty=n)) for n in (1, 2, 3)],
    )


def add_more_quick_reply() -> TextMessage:
    return TextMessage(
        "要再加一項，還是去結帳？",
        [
            QuickButton("➕ 再加一項", pb(act="add_more")),
            QuickButton("🛒 去結帳", pb(act="checkout")),
        ],
    )


def contact_prompt() -> TextMessage:
    return TextMessage(
        "請輸入收件資訊（宅配），用斜線或換行分隔皆可：\n"
        "姓名 / 電話 / 地址\n\n"
        "例：\n王小明 / 0912345678 / 台北市信義區市府路1號\n"
        "或分三行：\n王小明\n0912345678\n台北市信義區市府路1號"
    )


def main_menu_buttons() -> list[QuickButton]:
    return [
        QuickButton("🥭 下單", pb(act="start")),
        QuickButton("📋 價目表", pb(act="price")),
        QuickButton("🔍 查訂單", pb(act="my_orders")),
        QuickButton("💸 回報轉帳", pb(act="report")),
    ]


def welcome_message() -> TextMessage:
    return TextMessage(
        "🥭 歡迎光臨芒果狗！新鮮直送芒果團購 🛒\n"
        "點下面的按鈕，或直接輸入「下單／價目表／查訂單／回報」都可以喔～",
        main_menu_buttons(),
    )


def price_list(catalog: Catalog) -> TextMessage:
    lines = ["🥭 芒果價目表", "─────────"]
    for spec in catalog.specs():
        lines.append(f"【{spec}】")
        for p in catalog.by_spec(spec):
            lines.append(f"  {p.grade}　${p.price}")
    lines.append("─────────")
    lines.append("運費（同址）：1箱 $150；2箱以上 $250")
    return TextMessage("\n".join(lines), [QuickButton("立即下單", pb(act="start"))])


# ---- 訂單確認卡（Flex）----


def _kv_row(label: str, value: str, *, bold: bool = False) -> dict:
    return {
        "type": "box",
        "layout": "horizontal",
        "contents": [
            {"type": "text", "text": label, "size": "sm", "color": "#555555", "flex": 5},
            {
                "type": "text",
                "text": value,
                "size": "sm",
                "align": "end",
                "flex": 4,
                "weight": "bold" if bold else "regular",
            },
        ],
    }


def confirm_card(
    items: list[OrderItem],
    shipping_fee: int,
    total: int,
    boxes: int,
    customer_name: str,
    phone: str,
    address: str,
    token: str,
) -> FlexMessage:
    item_rows = [
        _kv_row(f"{i.display_name} ×{i.qty}", f"${i.subtotal}") for i in items
    ]
    bubble = {
        "type": "bubble",
        "body": {
            "type": "box",
            "layout": "vertical",
            "spacing": "sm",
            "contents": [
                {"type": "text", "text": "🥭 訂單確認", "weight": "bold", "size": "lg"},
                {"type": "separator", "margin": "md"},
                *item_rows,
                _kv_row(f"運費（宅配，{boxes}箱）", f"${shipping_fee}"),
                {"type": "separator", "margin": "md"},
                _kv_row("合計", f"${total}", bold=True),
                {"type": "separator", "margin": "md"},
                {"type": "text", "text": f"收件：{customer_name} / {phone}", "size": "sm", "wrap": True},
                {"type": "text", "text": f"地址：{address}", "size": "sm", "wrap": True},
            ],
        },
        "footer": {
            "type": "box",
            "layout": "horizontal",
            "spacing": "sm",
            "contents": [
                {
                    "type": "button",
                    "style": "primary",
                    "color": "#E8A33D",
                    "action": {
                        "type": "postback",
                        "label": "✅ 確認下單",
                        "data": pb(act="confirm", token=token),
                        "displayText": "確認下單",
                    },
                },
                {
                    "type": "button",
                    "style": "secondary",
                    "action": {
                        "type": "postback",
                        "label": "❌ 取消",
                        "data": pb(act="cancel_draft"),
                        "displayText": "取消",
                    },
                },
            ],
        },
    }
    return FlexMessage(alt_text=f"訂單確認 合計 ${total}", bubble=bubble)


def order_summary(order) -> str:
    lines = [f"訂單 {order.order_id}　[{STATUS_LABELS_ZH[order.status]}]"]
    for i in order.items:
        lines.append(f"  {i.display_name} ×{i.qty}　${i.subtotal}")
    lines.append(f"  運費 ${order.shipping_fee}　合計 ${order.total}")
    if order.status == OrderStatus.SHIPPED and order.tracking_no:
        lines.append(f"  物流單號：{order.tracking_no}")
    return "\n".join(lines)
