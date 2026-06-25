"""§10.1 golden path：下單→確認→付款提醒→回報(order_id)→出貨通知（只收到一次）。"""
from adapters.line.messages import pb
from domain.status import OrderStatus
from services.shipping_notify import ShippingNotifier


def test_golden_path(services, line):
    conv, repo, orders, pay = (
        services["conversation"],
        services["repo"],
        services["orders"],
        services["payments"],
    )
    user = "Ugolden"

    # 1) 下單（兩箱）
    conv.handle_text(user, "下單")
    conv.handle_postback(user, pb(act="spec", spec="10斤箱裝"))
    conv.handle_postback(user, pb(act="grade", sku="10JIN_18"))
    conv.handle_postback(user, pb(act="qty", qty=1))
    conv.handle_postback(user, pb(act="add_more"))
    conv.handle_postback(user, pb(act="spec", spec="5斤禮盒裝"))
    conv.handle_postback(user, pb(act="grade", sku="5JIN_12"))
    conv.handle_postback(user, pb(act="qty", qty=1))
    conv.handle_postback(user, pb(act="checkout"))
    card = conv.handle_text(user, "王小明 / 0912345678 / 台北市信義區市府路1號")[0]
    token = repo.get_session(user)["draft"]["confirm_token"]

    # 2) 確認成立 → 付款提醒
    confirm_out = conv.handle_postback(user, pb(act="confirm", token=token))
    assert "成立" in confirm_out[0].alt_text  # 成功卡（Flex）
    order = orders.list_for_user(user)[0]
    expected_total = 950 + 380 + 250  # 兩箱運費 250
    assert order.total == expected_total
    # 匯款資訊在成功卡 body 內
    import json
    assert "玉山" in json.dumps(confirm_out[0].bubble, ensure_ascii=False)

    # 3) 回報轉帳（帶 order_id，金額相符）
    rep = pay.begin_or_report(user, f"回報 {order.order_id} 54321 {expected_total}")
    assert "對帳" in rep[0].text
    assert repo.get_order(order.order_id).status == OrderStatus.PAID_REPORTED

    # 4) 團隊對帳 → paid
    repo.update_status(order.order_id, OrderStatus.PAID)

    # 5) 出貨通知（idempotent：只送一次）
    notifier = ShippingNotifier(repo, sheets_sync=None, line_client=line)
    o = repo.get_order(order.order_id)
    notifier.handle_shipped(o, "TW999888")
    notifier.handle_shipped(repo.get_order(order.order_id), "TW999888")  # 第二輪 poll
    assert len(line.pushes) == 1  # 只收到一次
    assert repo.get_order(order.order_id).status == OrderStatus.SHIPPED
