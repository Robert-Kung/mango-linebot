from __future__ import annotations

import re
import secrets
from urllib.parse import parse_qs

from adapters.line import messages as M
from domain.pricing import build_item, quote_order

# 對話步驟
IDLE = "IDLE"
SELECT_SPEC = "SELECT_SPEC"
SELECT_GRADE = "SELECT_GRADE"
INPUT_QTY = "INPUT_QTY"
ADD_MORE = "ADD_MORE"
INPUT_CONTACT = "INPUT_CONTACT"
CONFIRM = "CONFIRM"
EDIT_ITEMS = "EDIT_ITEMS"

MAX_QTY = 99

_START_WORDS = {"下單", "我要下單", "訂購", "買芒果"}
_PRICE_WORDS = {"價目表", "看商品", "商品", "價格", "menu"}
_QUERY_WORDS = {"查訂單", "我的訂單", "訂單查詢"}
_PAY_WORDS = {"回報", "我轉帳了", "轉帳回報", "付款回報"}
_FAQ_WORDS = {"運費", "運費說明", "運費多少"}
_CONTACT_WORDS = {"客服", "找客服", "聯絡客服", "聯絡"}


def _parse_data(data: str) -> dict:
    return {k: v[0] for k, v in parse_qs(data, keep_blank_values=True).items()}


class ConversationService:
    """下單對話狀態機（模板為主）。回傳 OutgoingMessage 清單，副作用經注入服務。"""

    def __init__(self, repo, catalog, order_service, payment_service=None, profile=None,
                 contact_info="", product_image_url=None):
        from services.order_service import _as_holder

        self.repo = repo
        self._holder = _as_holder(catalog)  # Catalog 或 ConfigHolder
        self.orders = order_service
        self.payments = payment_service
        self.profile = profile  # callable(user_id) -> LINE 顯示名稱；可為 None
        self.contact_info = contact_info
        self.product_image_url = product_image_url  # callable(sku)->url|None；可為 None

    @property
    def catalog(self):
        return self._holder.catalog  # 每次取當下快照 → 熱重載即時生效

    # ---- 入口 ----

    def handle_text(self, user_id: str, text: str) -> list:
        text = text.strip()
        low = text.lower()
        if text in _PRICE_WORDS or low in _PRICE_WORDS:
            return [M.price_list(self.catalog)]
        if text in _QUERY_WORDS:
            return self._list_orders(user_id)
        if text in _FAQ_WORDS:
            return [M.faq_message(self.catalog)]
        if text in _CONTACT_WORDS:
            return [M.contact_message(self.contact_info)]
        if text in _START_WORDS:
            return self._start(user_id)
        if text.startswith("取消"):
            return self._cancel_command(user_id, text)
        if text in _PAY_WORDS or text.startswith("回報"):
            if self.payments:
                return self.payments.begin_or_report(user_id, text)
            return [M.TextMessage("付款回報功能尚未啟用，請洽客服。")]

        # 步驟性輸入
        sess = self.repo.get_session(user_id)
        step = sess["step"] if sess else IDLE
        if step == INPUT_QTY:
            return self._input_qty_text(user_id, sess, text)
        if step == INPUT_CONTACT:
            return self._input_contact(user_id, sess, text)
        if self.payments and self.payments.is_awaiting(user_id):
            return self.payments.handle_report_input(user_id, text)

        # 下單途中打了非預期文字：提示用按鈕、保留進度，不重置
        if step == SELECT_SPEC:
            return [M.TextMessage("請點下方按鈕選擇規格 🙂"), M.spec_quick_reply()]
        if step == SELECT_GRADE:
            spec = sess["draft"].get("pending_spec")
            if spec:
                return [M.TextMessage("請點下方按鈕選擇粒數 🙂"),
                        M.grade_quick_reply(spec, self.catalog)]
            return [M.spec_quick_reply()]
        if step == ADD_MORE:
            return [M.TextMessage("請選擇要再加一項或去結帳 🙂"), M.add_more_quick_reply()]
        if step == EDIT_ITEMS:
            items = [build_item(self.catalog, it["sku"], it["qty"]) for it in sess["draft"]["items"]]
            return [M.TextMessage("請用卡片上的按鈕修改品項 🙂"), M.cart_view(items)]

        # 閒置且看不懂 → 給歡迎介紹與選單，不直接進下單
        return [M.welcome_message()]

    def handle_postback(self, user_id: str, data: str) -> list:
        d = _parse_data(data)
        act = d.get("act")
        if act == "start":
            return self._start(user_id)
        if act == "price":
            return [M.price_list(self.catalog)]
        if act == "my_orders":
            return self._list_orders(user_id)
        if act == "report":
            if self.payments:
                return self.payments.begin_or_report(user_id, "回報")
            return [M.TextMessage("付款回報功能尚未啟用，請洽客服。")]
        if act == "faq":
            return [M.faq_message(self.catalog)]
        if act == "contact":
            return [M.contact_message(self.contact_info)]
        if act == "spec":
            return self._select_spec(user_id, d["spec"])
        if act == "grade":
            return self._select_grade(user_id, d["sku"])
        if act == "qty":
            return self._set_qty(user_id, int(d["qty"]))
        if act == "add_more":
            return self._add_more(user_id)
        if act == "checkout":
            return self._checkout(user_id)
        if act == "confirm":
            return self._confirm(user_id, d.get("token", ""))
        if act == "edit_addr":
            return self._edit_addr(user_id)
        if act == "edit_items":
            return self._edit_items(user_id)
        if act == "remove_item":
            return self._remove_item(user_id, int(d.get("idx", -1)))
        if act == "done_edit":
            return self._checkout(user_id)
        if act == "cancel_draft":
            self.repo.clear_session(user_id)
            return [M.TextMessage("已取消，未建立訂單。需要重新下單再跟我說「下單」。")]
        if act == "cancel_order":
            return self._do_cancel(user_id, d.get("order_id", ""))
        return [M.TextMessage("看不懂這個操作，輸入「下單」重新開始。")]

    # ---- 下單流程 ----

    def _start(self, user_id: str) -> list:
        self.repo.save_session(user_id, SELECT_SPEC, {"items": []})
        return [M.spec_quick_reply()]

    def _select_spec(self, user_id: str, spec: str) -> list:
        sess = self.repo.get_session(user_id) or {"draft": {"items": []}}
        draft = sess["draft"]
        if spec not in self.catalog.specs():
            return [M.spec_quick_reply()]
        draft["pending_spec"] = spec  # 供非預期文字時重新提示粒數
        self.repo.save_session(user_id, SELECT_GRADE, draft)
        # 商品圖卡（有圖出圖、缺圖純文字泡泡）+ Quick Reply 後援
        carousel = M.grade_carousel(spec, self.catalog, self.product_image_url)
        if carousel is None:
            return [M.grade_quick_reply(spec, self.catalog)]
        return [M.TextMessage(f"請選擇「{spec}」粒數級："), carousel]

    def _select_grade(self, user_id: str, sku: str) -> list:
        sess = self.repo.get_session(user_id)
        if not sess:
            return self._start(user_id)
        if self.catalog.get(sku) is None:
            return [M.TextMessage("找不到該品項，請重新選擇。"), M.spec_quick_reply()]
        draft = sess["draft"]
        draft["pending_sku"] = sku
        self.repo.save_session(user_id, INPUT_QTY, draft)
        return [M.qty_quick_reply()]

    def _set_qty(self, user_id: str, qty: int) -> list:
        sess = self.repo.get_session(user_id)
        if not sess or "pending_sku" not in sess["draft"]:
            return self._start(user_id)
        if qty < 1 or qty > MAX_QTY:
            return [M.TextMessage(f"數量請輸入 1～{MAX_QTY} 之間。"), M.qty_quick_reply()]
        draft = sess["draft"]
        sku = draft.pop("pending_sku")
        draft["items"].append({"sku": sku, "qty": qty})
        self.repo.save_session(user_id, ADD_MORE, draft)
        return [M.add_more_quick_reply()]

    def _input_qty_text(self, user_id: str, sess: dict, text: str) -> list:
        if not text.isdigit():
            return [M.TextMessage("請輸入數字作為數量，或點選按鈕。"), M.qty_quick_reply()]
        return self._set_qty(user_id, int(text))

    def _add_more(self, user_id: str) -> list:
        sess = self.repo.get_session(user_id)
        if not sess:
            return self._start(user_id)
        self.repo.save_session(user_id, SELECT_SPEC, sess["draft"])
        return [M.spec_quick_reply()]

    def _checkout(self, user_id: str) -> list:
        sess = self.repo.get_session(user_id)
        if not sess or not sess["draft"].get("items"):
            return [M.TextMessage("購物車是空的，先選購吧。"), M.spec_quick_reply()]
        draft = sess["draft"]
        # 已有收件資訊（修改品項後回來）→ 直接重出確認卡（新 token）；否則先問收件
        if all(draft.get(k) for k in ("customer_name", "phone", "address")):
            return [self._show_confirm(user_id, draft)]
        self.repo.save_session(user_id, INPUT_CONTACT, draft)
        return [M.contact_prompt()]

    def _input_contact(self, user_id: str, sess: dict, text: str) -> list:
        # 斜線或換行皆可分隔：姓名 / 電話 / 地址 或三行各一
        parts = re.split(r"[/／\n\r]+", text)
        parts = [p.strip() for p in parts if p.strip()]
        if len(parts) < 3:
            return [M.TextMessage("格式不太對，請用「姓名 / 電話 / 地址」再輸入一次。")]
        name, phone, address = parts[0], parts[1], "／".join(parts[2:])
        digits = re.sub(r"\D", "", phone)
        if len(digits) < 8:
            return [M.TextMessage("電話看起來不完整，請確認後再輸入一次。")]
        if len(address) < 6:
            return [M.TextMessage("地址請填完整（含縣市），再輸入一次。")]

        draft = sess["draft"]
        draft.update({"customer_name": name, "phone": digits, "address": address})
        return [self._show_confirm(user_id, draft)]

    def _show_confirm(self, user_id: str, draft: dict):
        """核發新的一次性 token 並出確認卡（下單與修改後都走這裡）。"""
        draft["confirm_token"] = secrets.token_hex(8)
        self.repo.save_session(user_id, CONFIRM, draft)
        items = [build_item(self.catalog, it["sku"], it["qty"]) for it in draft["items"]]
        q = quote_order(items, self.catalog)
        return M.confirm_card(
            items=items,
            shipping_fee=q.shipping_fee,
            total=q.total,
            boxes=q.boxes,
            customer_name=draft["customer_name"],
            phone=draft["phone"],
            address=draft["address"],
            token=draft["confirm_token"],
        )

    # ---- 修改草稿 ----

    def _edit_addr(self, user_id: str) -> list:
        sess = self.repo.get_session(user_id)
        if not sess:
            return self._start(user_id)
        self.repo.save_session(user_id, INPUT_CONTACT, sess["draft"])
        return [M.TextMessage("好的，請重新輸入收件資訊："), M.contact_prompt()]

    def _edit_items(self, user_id: str) -> list:
        sess = self.repo.get_session(user_id)
        if not sess or not sess["draft"].get("items"):
            return self._start(user_id)
        self.repo.save_session(user_id, EDIT_ITEMS, sess["draft"])
        items = [build_item(self.catalog, it["sku"], it["qty"]) for it in sess["draft"]["items"]]
        return [M.cart_view(items)]

    def _remove_item(self, user_id: str, idx: int) -> list:
        sess = self.repo.get_session(user_id)
        if not sess:
            return self._start(user_id)
        draft = sess["draft"]
        if 0 <= idx < len(draft["items"]):
            draft["items"].pop(idx)
        if not draft["items"]:
            self.repo.save_session(user_id, SELECT_SPEC, draft)
            return [M.TextMessage("品項已全部移除，請重新選購。"), M.spec_quick_reply()]
        self.repo.save_session(user_id, EDIT_ITEMS, draft)
        items = [build_item(self.catalog, it["sku"], it["qty"]) for it in draft["items"]]
        return [M.cart_view(items)]

    def _confirm(self, user_id: str, token: str) -> list:
        # 原子消費 token：重複點擊 / 逾時重送同 postback → 取不到草稿，不重複成單
        draft = self.repo.consume_session_token(user_id, token)
        if draft is None:
            return [M.TextMessage("這筆訂單已經成立或已處理過囉，輸入「查訂單」可查看狀態。")]
        if self.profile:
            draft["line_display_name"] = self.profile(user_id)
        try:
            order = self.orders.create_from_draft(user_id, draft)
        except self.orders.ItemUnavailable as e:
            self.repo.clear_session(user_id)
            return [M.TextMessage(f"很抱歉，「{e.display}」已售完/下架，請重新選購 🙏"),
                    M.spec_quick_reply()]
        bank = self.payments.bank_info_display if self.payments else "請洽客服"
        msgs = [M.success_card(order.order_id, order.total, order.shipping_fee, bank)]
        # Flex 內文字無法長按複製 → 帳號另發純文字訊息（可長按複製）
        if bank and bank != "請洽客服":
            msgs.append(M.TextMessage(f"💳 匯款帳號（可長按複製）\n{bank}"))
        return msgs

    # ---- 查詢 / 取消 ----

    def _list_orders(self, user_id: str) -> list:
        orders = self.orders.list_for_user(user_id)
        if not orders:
            return [M.TextMessage("你目前沒有訂單。輸入「下單」開始選購。")]
        blocks = [M.order_summary(o) for o in orders]
        return [M.TextMessage("\n──────────\n".join(blocks))]

    def _cancel_command(self, user_id: str, text: str) -> list:
        m = re.search(r"(M\d{6}-\d{3})", text)
        if not m:
            pend = self.repo.list_pending_payment(user_id)
            if not pend:
                return [M.TextMessage("沒有可取消的待付款訂單。")]
            lines = "\n".join(f"  {o.order_id}（${o.total}）" for o in pend)
            return [M.TextMessage(f"請指定要取消的訂單編號，例如「取消 {pend[0].order_id}」：\n{lines}")]
        return self._do_cancel(user_id, m.group(1))

    def _do_cancel(self, user_id: str, order_id: str) -> list:
        from services.order_service import CancelNotAllowed

        try:
            order = self.orders.cancel(order_id, user_id)
        except KeyError:
            return [M.TextMessage("查無此訂單。")]
        except CancelNotAllowed:
            return [M.TextMessage("此訂單已付款或已出貨，無法自行取消，請洽客服。")]
        return [M.TextMessage(f"訂單 {order.order_id} 已取消。")]
