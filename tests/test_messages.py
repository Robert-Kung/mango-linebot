from adapters.line import messages as M
from domain.pricing import build_item


def test_quick_reply_dict_shape():
    msg = M.spec_quick_reply()
    d = msg.to_line_dict()
    assert d["type"] == "text"
    items = d["quickReply"]["items"]
    assert len(items) == 2
    assert all(i["action"]["type"] == "postback" for i in items)
    assert "act=spec" in items[0]["action"]["data"]


def test_grade_quick_reply_lists_five(catalog):
    d = M.grade_quick_reply("10斤箱裝", catalog).to_line_dict()
    assert len(d["quickReply"]["items"]) == 5


def test_confirm_card_flex(catalog):
    items = [build_item(catalog, "10JIN_18", 1), build_item(catalog, "5JIN_12", 1)]
    card = M.confirm_card(items, 250, 1580, 2, "王小明", "0912345678", "台北市", "tok123")
    d = card.to_line_dict()
    assert d["type"] == "flex"
    assert d["contents"]["type"] == "bubble"
    footer = d["contents"]["footer"]["contents"]
    confirm_btn = footer[0]["action"]
    assert "token=tok123" in confirm_btn["data"]
    assert "act=confirm" in confirm_btn["data"]


def test_price_list_has_all_skus(catalog):
    text = M.price_list(catalog).to_line_dict()["text"]
    assert "18粒裝" in text
    assert "$950" in text


def test_welcome_message_has_menu_buttons():
    d = M.welcome_message().to_line_dict()
    items = d["quickReply"]["items"]
    assert len(items) == 4
    datas = [i["action"]["data"] for i in items]
    assert any("act=start" in x for x in datas)
    assert any("act=price" in x for x in datas)
    assert any("act=my_orders" in x for x in datas)
    assert any("act=report" in x for x in datas)


def test_order_to_row_splits_spec_grade_qty_and_phone_is_text(catalog):
    from adapters.sheets.columns import COL_INDEX, order_to_row
    from domain.order import Order, OrderItem

    o = Order(
        order_id="M260624-001",
        line_user_id="U1",
        customer_name="王小明",
        phone="0912345678",
        address="台北市",
        items=[
            OrderItem("10JIN_18", "10斤箱裝", "18粒裝", 1, 950),
            OrderItem("5JIN_12", "5斤禮盒裝", "12粒裝", 2, 380),
        ],
        shipping_fee=250,
        total=1960,
    )
    row = order_to_row(o)
    assert row[COL_INDEX["電話"]] == "0912345678"  # 字串，保留前導 0
    assert row[COL_INDEX["規格"]] == "10斤箱裝\n5斤禮盒裝"
    assert row[COL_INDEX["粒數"]] == "18粒裝\n12粒裝"
    assert row[COL_INDEX["數量"]] == "1\n2"
