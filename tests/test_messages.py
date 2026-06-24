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
