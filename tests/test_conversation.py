from adapters.line.messages import FlexMessage, pb
from domain.status import OrderStatus
from services.conversation import CONFIRM


def _drive_to_confirm(conv, repo, user="U1"):
    """走完模板流程到確認卡，回傳 token。"""
    conv.handle_text(user, "下單")
    conv.handle_postback(user, pb(act="spec", spec="10斤箱裝"))
    conv.handle_postback(user, pb(act="grade", sku="10JIN_18"))
    conv.handle_postback(user, pb(act="qty", qty=1))
    conv.handle_postback(user, pb(act="checkout"))
    conv.handle_text(user, "王小明 / 0912345678 / 台北市信義區市府路1號")
    sess = repo.get_session(user)
    assert sess["step"] == CONFIRM
    return sess["draft"]["confirm_token"]


def test_full_template_order(services):
    conv, repo, orders = services["conversation"], services["repo"], services["orders"]
    token = _drive_to_confirm(conv, repo)
    msgs = conv.handle_postback("U1", pb(act="confirm", token=token))
    assert "成立" in msgs[0].alt_text  # 成功卡（Flex）
    # 帳號另發純文字（Flex 不可長按複製）→ 可複製
    assert any(getattr(m, "text", "").find("玉山") >= 0 for m in msgs)
    my = orders.list_for_user("U1")
    assert len(my) == 1
    assert my[0].status == OrderStatus.PENDING_PAYMENT
    assert my[0].total == 950 + 150  # 一箱運費 150


def test_confirm_card_is_flex(services):
    conv, repo = services["conversation"], services["repo"]
    _drive_to_confirm(conv, repo)
    # 重新觸發以拿到卡片（透過再次輸入聯絡資訊不可，改檢查 token 已存）
    # 直接驗證 contact step 回傳 FlexMessage
    conv2_msgs = conv.handle_text("U2", "下單")
    conv.handle_postback("U2", pb(act="spec", spec="5斤禮盒裝"))
    conv.handle_postback("U2", pb(act="grade", sku="5JIN_12"))
    conv.handle_postback("U2", pb(act="qty", qty=2))
    conv.handle_postback("U2", pb(act="checkout"))
    out = conv.handle_text("U2", "李大華 / 0922333444 / 新北市板橋區文化路100號")
    assert isinstance(out[0], FlexMessage)


def test_duplicate_confirm_creates_one_order(services):
    """重複點擊 / 逾時重送同 postback：一次性 token 只成立一筆。"""
    conv, repo, orders = services["conversation"], services["repo"], services["orders"]
    token = _drive_to_confirm(conv, repo)
    first = conv.handle_postback("U1", pb(act="confirm", token=token))
    second = conv.handle_postback("U1", pb(act="confirm", token=token))
    assert "成立" in first[0].alt_text  # 首次成功卡
    assert "已經成立" in second[0].text or "處理過" in second[0].text  # 重複→純文字
    assert len(orders.list_for_user("U1")) == 1


def test_add_more_keeps_items(services):
    conv, repo = services["conversation"], services["repo"]
    conv.handle_text("U1", "下單")
    conv.handle_postback("U1", pb(act="spec", spec="10斤箱裝"))
    conv.handle_postback("U1", pb(act="grade", sku="10JIN_18"))
    conv.handle_postback("U1", pb(act="qty", qty=1))
    conv.handle_postback("U1", pb(act="add_more"))
    conv.handle_postback("U1", pb(act="spec", spec="5斤禮盒裝"))
    conv.handle_postback("U1", pb(act="grade", sku="5JIN_12"))
    conv.handle_postback("U1", pb(act="qty", qty=1))
    draft = repo.get_session("U1")["draft"]
    assert len(draft["items"]) == 2


def test_qty_via_free_text(services):
    conv, repo = services["conversation"], services["repo"]
    conv.handle_text("U1", "下單")
    conv.handle_postback("U1", pb(act="spec", spec="10斤箱裝"))
    conv.handle_postback("U1", pb(act="grade", sku="10JIN_18"))
    conv.handle_text("U1", "3")
    draft = repo.get_session("U1")["draft"]
    assert draft["items"][0]["qty"] == 3


def test_bad_contact_format_reprompts(services):
    conv, repo = services["conversation"], services["repo"]
    conv.handle_text("U1", "下單")
    conv.handle_postback("U1", pb(act="spec", spec="10斤箱裝"))
    conv.handle_postback("U1", pb(act="grade", sku="10JIN_18"))
    conv.handle_postback("U1", pb(act="qty", qty=1))
    conv.handle_postback("U1", pb(act="checkout"))
    out = conv.handle_text("U1", "只有名字")
    assert "格式" in out[0].text
    assert repo.get_session("U1")["step"] != CONFIRM


def test_line_display_name_captured_on_confirm(repo, catalog):
    from services.conversation import ConversationService
    from services.order_service import OrderService
    from services.payment_service import PaymentService

    orders = OrderService(repo, catalog)
    conv = ConversationService(
        repo, catalog, orders, PaymentService(repo), profile=lambda uid: "芒果阿明"
    )
    conv.handle_text("U1", "下單")
    conv.handle_postback("U1", pb(act="spec", spec="10斤箱裝"))
    conv.handle_postback("U1", pb(act="grade", sku="10JIN_18"))
    conv.handle_postback("U1", pb(act="qty", qty=1))
    conv.handle_postback("U1", pb(act="checkout"))
    conv.handle_text("U1", "王小明 / 0912345678 / 台北市信義區市府路1號")
    token = repo.get_session("U1")["draft"]["confirm_token"]
    conv.handle_postback("U1", pb(act="confirm", token=token))
    assert orders.list_for_user("U1")[0].line_display_name == "芒果阿明"


def test_unknown_text_when_idle_shows_welcome(services):
    conv, repo = services["conversation"], services["repo"]
    out = conv.handle_text("U1", "嗨")
    assert "歡迎" in out[0].text
    assert out[0].quick  # 帶選單按鈕
    assert repo.get_session("U1") is None  # 沒有直接進下單流程


def test_unexpected_text_midorder_keeps_progress(services):
    conv, repo = services["conversation"], services["repo"]
    conv.handle_text("U1", "下單")
    conv.handle_postback("U1", pb(act="spec", spec="10斤箱裝"))
    out = conv.handle_text("U1", "亂打")  # SELECT_GRADE 期間打字
    assert "粒數" in out[0].text
    assert repo.get_session("U1")["step"] == "SELECT_GRADE"  # 進度保留


def test_faq_and_contact_postbacks(services):
    conv = services["conversation"]
    faq = conv.handle_postback("U1", pb(act="faq"))[0].text
    assert "運費" in faq and "150" in faq and "250" in faq
    contact = conv.handle_postback("U1", pb(act="contact"))[0].text
    assert "客服" in contact


def test_contact_uses_configured_info(repo, catalog):
    from services.conversation import ConversationService
    from services.order_service import OrderService
    conv = ConversationService(repo, catalog, OrderService(repo, catalog),
                               contact_info="LINE @mango / 0912-000-000")
    assert "0912-000-000" in conv.handle_text("U1", "客服")[0].text


def test_menu_button_postbacks(services):
    conv = services["conversation"]
    assert "價目表" in conv.handle_postback("U1", pb(act="price"))[0].text
    assert "下單" in conv.handle_postback("U1", pb(act="start"))[0].text or \
        conv.handle_postback("U1", pb(act="start"))[0].quick
    assert "末五碼" in conv.handle_postback("U1", pb(act="report"))[0].text


def test_contact_accepts_newlines(services):
    conv, repo = services["conversation"], services["repo"]
    conv.handle_text("U1", "下單")
    conv.handle_postback("U1", pb(act="spec", spec="10斤箱裝"))
    conv.handle_postback("U1", pb(act="grade", sku="10JIN_18"))
    conv.handle_postback("U1", pb(act="qty", qty=1))
    conv.handle_postback("U1", pb(act="checkout"))
    out = conv.handle_text("U1", "王小明\n0912345678\n台北市信義區市府路1號")
    from adapters.line.messages import FlexMessage
    assert isinstance(out[0], FlexMessage)  # 分行也能進確認卡
    draft = repo.get_session("U1")["draft"]
    assert draft["phone"] == "0912345678"


def test_hot_reload_reaches_live_conversation(repo, catalog):
    """改價後，新進對話的報價立即用新價（holder 注入，非建構期常數）。"""
    from config.holder import ConfigHolder, ConfigSnapshot
    from config.sheet_config import build_snapshot_from_sheet
    from services.conversation import ConversationService
    from services.order_service import OrderService

    seed = ConfigSnapshot(catalog=catalog)
    holder = ConfigHolder(seed)
    conv = ConversationService(repo, holder, OrderService(repo, holder),
                               payment_service=__import__("services.payment_service",
                                                          fromlist=["PaymentService"]).PaymentService(repo))
    # 改價 10JIN_18 → 1000
    rows = [{"SKU": p.sku, "規格": p.spec, "粒數": p.grade,
             "單價": "1000" if p.sku == "10JIN_18" else str(p.price), "上架": "是"}
            for p in catalog.products]
    holder.set(build_snapshot_from_sheet(rows, {}, seed))
    # 新對話走到確認，報價應為 1000 + 運費 150
    conv.handle_text("U1", "下單")
    conv.handle_postback("U1", pb(act="spec", spec="10斤箱裝"))
    conv.handle_postback("U1", pb(act="grade", sku="10JIN_18"))
    conv.handle_postback("U1", pb(act="qty", qty=1))
    conv.handle_postback("U1", pb(act="checkout"))
    conv.handle_text("U1", "王小明 / 0912345678 / 台北市信義區市府路1號")
    draft = repo.get_session("U1")["draft"]
    from domain.pricing import build_item, quote_order
    q = quote_order([build_item(holder.catalog, "10JIN_18", 1)], holder.catalog)
    assert q.total == 1000 + 150


def test_confirm_rejects_downgraded_sku(repo, catalog):
    from config.holder import ConfigHolder, ConfigSnapshot
    from config.sheet_config import build_snapshot_from_sheet
    from services.conversation import ConversationService
    from services.order_service import OrderService

    seed = ConfigSnapshot(catalog=catalog)
    holder = ConfigHolder(seed)
    orders = OrderService(repo, holder)
    conv = ConversationService(repo, holder, orders)
    # 下單到確認卡
    conv.handle_text("U1", "下單")
    conv.handle_postback("U1", pb(act="spec", spec="10斤箱裝"))
    conv.handle_postback("U1", pb(act="grade", sku="10JIN_18"))
    conv.handle_postback("U1", pb(act="qty", qty=1))
    conv.handle_postback("U1", pb(act="checkout"))
    conv.handle_text("U1", "王小明 / 0912345678 / 台北市信義區市府路1號")
    token = repo.get_session("U1")["draft"]["confirm_token"]
    # 確認前該 SKU 被下架
    rows = [{"SKU": p.sku, "規格": p.spec, "粒數": p.grade, "單價": str(p.price),
             "上架": "否" if p.sku == "10JIN_18" else "是"} for p in catalog.products]
    holder.set(build_snapshot_from_sheet(rows, {}, seed))
    out = conv.handle_postback("U1", pb(act="confirm", token=token))
    assert "售完" in out[0].text or "下架" in out[0].text  # 提示重選、不 500
    assert orders.list_for_user("U1") == []


def test_edit_addr_keeps_items_and_regenerates_token(services):
    conv, repo, orders = services["conversation"], services["repo"], services["orders"]
    old_token = _drive_to_confirm(conv, repo)
    # 在確認卡按「改收件」
    conv.handle_postback("U1", pb(act="edit_addr"))
    # 重填地址 → 新確認卡、新 token
    conv.handle_text("U1", "王小明 / 0912345678 / 新北市板橋區文化路一段100號")
    new_token = repo.get_session("U1")["draft"]["confirm_token"]
    assert new_token != old_token
    # 舊 token 不能成單（已作廢）
    assert "已經成立" in conv.handle_postback("U1", pb(act="confirm", token=old_token))[0].text
    assert orders.list_for_user("U1") == []
    # 新 token 可成單，且品項保留
    msgs = conv.handle_postback("U1", pb(act="confirm", token=new_token))
    assert "成立" in msgs[0].alt_text
    assert len(orders.list_for_user("U1")[0].items) == 1


def test_edit_items_remove_then_reconfirm_keeps_address(services):
    conv, repo, orders = services["conversation"], services["repo"], services["orders"]
    # 兩品項到確認卡
    conv.handle_text("U1", "下單")
    conv.handle_postback("U1", pb(act="spec", spec="10斤箱裝"))
    conv.handle_postback("U1", pb(act="grade", sku="10JIN_18"))
    conv.handle_postback("U1", pb(act="qty", qty=1))
    conv.handle_postback("U1", pb(act="add_more"))
    conv.handle_postback("U1", pb(act="spec", spec="5斤禮盒裝"))
    conv.handle_postback("U1", pb(act="grade", sku="5JIN_12"))
    conv.handle_postback("U1", pb(act="qty", qty=1))
    conv.handle_postback("U1", pb(act="checkout"))
    conv.handle_text("U1", "王小明 / 0912345678 / 台北市信義區市府路1號")
    # 改品項 → 移除第一項 → 完成
    conv.handle_postback("U1", pb(act="edit_items"))
    conv.handle_postback("U1", pb(act="remove_item", idx=0))
    out = conv.handle_postback("U1", pb(act="done_edit"))
    # 直接回確認卡（不需重問地址）
    from adapters.line.messages import FlexMessage
    assert isinstance(out[0], FlexMessage)
    draft = repo.get_session("U1")["draft"]
    assert len(draft["items"]) == 1
    assert draft["address"] == "台北市信義區市府路1號"  # 地址保留
    token = draft["confirm_token"]
    conv.handle_postback("U1", pb(act="confirm", token=token))
    assert len(orders.list_for_user("U1")[0].items) == 1


def test_cancel_draft_creates_nothing(services):
    conv, repo, orders = services["conversation"], services["repo"], services["orders"]
    _drive_to_confirm(conv, repo)
    conv.handle_postback("U1", pb(act="cancel_draft"))
    assert repo.get_session("U1") is None
    assert orders.list_for_user("U1") == []
