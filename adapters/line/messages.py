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


def _product_bubble(product, image_url: str | None) -> dict:
    bubble: dict = {"type": "bubble", "size": "kilo"}
    if image_url:
        bubble["hero"] = {
            "type": "image", "url": image_url,
            "size": "full", "aspectRatio": "1:1", "aspectMode": "cover",
        }
    bubble["body"] = {
        "type": "box", "layout": "vertical", "spacing": "sm",
        "contents": [
            {"type": "text", "text": product.grade, "weight": "bold", "size": "xl"},
            {"type": "text", "text": product.spec, "size": "sm", "color": "#999999"},
            {"type": "text", "text": f"${product.price}", "weight": "bold",
             "size": "xl", "color": "#D98324"},
        ],
    }
    bubble["footer"] = {
        "type": "box", "layout": "vertical",
        "contents": [{
            "type": "button", "style": "primary", "color": "#E8A33D",
            "action": {"type": "postback", "label": "選這個",
                       "data": pb(act="grade", sku=product.sku),
                       "displayText": f"選 {product.display_name}"},
        }],
    }
    return bubble


def grade_carousel(spec: str, catalog: Catalog, image_url_fn=None) -> FlexMessage | None:
    """某規格各粒數的 Flex Carousel：有圖出圖、無圖純文字泡泡。空則回 None（由呼叫端退純文字）。"""
    products = catalog.by_spec(spec)
    if not products:
        return None
    bubbles = [
        _product_bubble(p, image_url_fn(p.sku) if image_url_fn else None)
        for p in products
    ]
    return FlexMessage(alt_text=f"{spec} 粒數選擇", bubble={"type": "carousel", "contents": bubbles})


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


def faq_message(catalog: Catalog) -> TextMessage:
    s = catalog.shipping
    fee1 = s.fee_by_boxes.get(1)
    return TextMessage(
        "🚚 運費說明（宅配，依同一收件地址總箱數）：\n"
        f"・1 箱：${fee1}\n"
        f"・2 箱：${s.fee_2plus}\n"
        f"・3 箱以上：每 2 箱 ${s.fee_2plus} 累加（如 3 箱 ${s.fee_for_boxes(3)}、4 箱 ${s.fee_for_boxes(4)}）\n"
        "每個品項數量 1 算 1 箱；多項可併同址計箱。",
        main_menu_buttons(),
    )


def contact_message(contact_info: str = "") -> TextMessage:
    if contact_info.strip():
        return TextMessage(f"☎️ 客服聯絡方式：\n{contact_info.strip()}")
    return TextMessage("☎️ 已收到，我們會請真人客服盡快與你聯繫，謝謝！")


def price_list(catalog: Catalog) -> TextMessage:
    lines = ["🥭 芒果價目表", "─────────"]
    for spec in catalog.specs():
        lines.append(f"【{spec}】")
        for p in catalog.by_spec(spec):
            lines.append(f"  {p.grade}　${p.price}")
    lines.append("─────────")
    s = catalog.shipping
    lines.append(
        f"運費（同址）：1箱 ${s.fee_by_boxes[1]}；2箱 ${s.fee_2plus}；3箱以上累加（3箱 ${s.fee_for_boxes(3)}）"
    )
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
            "layout": "vertical",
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
                    "type": "box",
                    "layout": "horizontal",
                    "spacing": "sm",
                    "contents": [
                        {
                            "type": "button",
                            "style": "secondary",
                            "action": {
                                "type": "postback",
                                "label": "✏️ 改收件",
                                "data": pb(act="edit_addr"),
                                "displayText": "修改收件資訊",
                            },
                        },
                        {
                            "type": "button",
                            "style": "secondary",
                            "action": {
                                "type": "postback",
                                "label": "📦 改品項",
                                "data": pb(act="edit_items"),
                                "displayText": "修改品項",
                            },
                        },
                    ],
                },
                {
                    "type": "button",
                    "style": "link",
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


def success_card(order_id: str, total: int, shipping_fee: int, bank_info: str) -> FlexMessage:
    """下單成功卡：可長按複製的匯款帳號 + 一鍵回報。"""
    bubble = {
        "type": "bubble",
        "body": {
            "type": "box",
            "layout": "vertical",
            "spacing": "sm",
            "contents": [
                {"type": "text", "text": "✅ 訂單成立", "weight": "bold", "size": "lg", "color": "#2E7D32"},
                _kv_row("訂單編號", order_id),
                _kv_row("合計（含運）", f"${total}", bold=True),
                {"type": "separator", "margin": "md"},
                {"type": "text", "text": "匯款帳號", "size": "sm", "color": "#555555"},
                {"type": "text", "text": bank_info, "size": "md", "weight": "bold", "wrap": True},
                {"type": "text", "text": "（帳號另發一則純文字，可長按複製）",
                 "size": "xs", "color": "#888888", "wrap": True},
                {"type": "text", "text": "完成轉帳後請點下方回報末五碼與金額 🙏",
                 "size": "xs", "color": "#888888", "wrap": True, "margin": "md"},
            ],
        },
        "footer": {
            "type": "box",
            "layout": "vertical",
            "contents": [
                {
                    "type": "button",
                    "style": "primary",
                    "color": "#E8A33D",
                    "action": {
                        "type": "postback",
                        "label": "💸 我已轉帳回報",
                        "data": pb(act="report"),
                        "displayText": "回報轉帳",
                    },
                }
            ],
        },
    }
    return FlexMessage(alt_text=f"訂單 {order_id} 成立，合計 ${total}", bubble=bubble)


def cart_view(items: list[OrderItem]) -> FlexMessage:
    """購物車檢視：列出品項 + 各項移除鈕 + 加一項/完成。"""
    rows = []
    for idx, i in enumerate(items):
        rows.append({
            "type": "box",
            "layout": "horizontal",
            "spacing": "sm",
            "contents": [
                {"type": "text", "text": f"{i.display_name} ×{i.qty}", "size": "sm", "flex": 6, "wrap": True},
                {"type": "text", "text": f"${i.subtotal}", "size": "sm", "align": "end", "flex": 2},
                {
                    "type": "button",
                    "style": "link",
                    "height": "sm",
                    "flex": 2,
                    "action": {
                        "type": "postback",
                        "label": "移除",
                        "data": pb(act="remove_item", idx=idx),
                        "displayText": f"移除 {i.display_name}",
                    },
                },
            ],
        })
    bubble = {
        "type": "bubble",
        "body": {
            "type": "box",
            "layout": "vertical",
            "spacing": "sm",
            "contents": [
                {"type": "text", "text": "📦 修改品項", "weight": "bold", "size": "lg"},
                {"type": "separator", "margin": "md"},
                *rows,
            ],
        },
        "footer": {
            "type": "box",
            "layout": "horizontal",
            "spacing": "sm",
            "contents": [
                {
                    "type": "button",
                    "style": "secondary",
                    "action": {"type": "postback", "label": "➕ 加一項", "data": pb(act="add_more"),
                               "displayText": "再加一項"},
                },
                {
                    "type": "button",
                    "style": "primary",
                    "color": "#E8A33D",
                    "action": {"type": "postback", "label": "✅ 完成", "data": pb(act="done_edit"),
                               "displayText": "完成修改"},
                },
            ],
        },
    }
    return FlexMessage(alt_text="修改品項", bubble=bubble)


def order_summary(order) -> str:
    lines = [f"訂單 {order.order_id}　[{STATUS_LABELS_ZH[order.status]}]"]
    for i in order.items:
        lines.append(f"  {i.display_name} ×{i.qty}　${i.subtotal}")
    lines.append(f"  運費 ${order.shipping_fee}　合計 ${order.total}")
    if order.status == OrderStatus.SHIPPED and order.tracking_no:
        lines.append(f"  物流單號：{order.tracking_no}")
    return "\n".join(lines)
