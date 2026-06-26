from adapters.line import messages as M
from config.product_images import image_filename, make_image_url_fn


def test_image_filename_existing_and_missing():
    assert image_filename("10JIN_18") == "10JIN_18.jpeg"  # 已放圖
    assert image_filename("10JIN_28") is None              # 缺圖
    assert image_filename("5JIN_12") is None


def test_make_image_url_fn_https_only():
    fn = make_image_url_fn("https://api-mongobot.rouqikong.com/")
    assert fn("10JIN_18") == "https://api-mongobot.rouqikong.com/static/products/10JIN_18.jpeg"
    assert fn("10JIN_28") is None  # 缺圖
    # 非 https → 一律 None（Flex hero 需 https）
    assert make_image_url_fn("http://x.example")("10JIN_18") is None
    assert make_image_url_fn("")("10JIN_18") is None


def test_grade_carousel_image_and_text_fallback(catalog):
    fn = make_image_url_fn("https://api-mongobot.rouqikong.com")
    card = M.grade_carousel("10斤箱裝", catalog, fn)
    bubbles = card.to_line_dict()["contents"]["contents"]
    assert len(bubbles) == 5
    by_sku = {}  # 找出有圖/無圖各一驗證
    has_hero = [b for b in bubbles if "hero" in b]
    no_hero = [b for b in bubbles if "hero" not in b]
    assert has_hero and no_hero  # 18/20/24/15 有圖、28 無圖 → 圖文並行
    # 每泡泡都有選擇按鈕
    for b in bubbles:
        assert "act=grade" in b["footer"]["contents"][0]["action"]["data"]


def test_grade_carousel_without_image_fn_is_text_bubbles(catalog):
    card = M.grade_carousel("5斤禮盒裝", catalog, None)
    bubbles = card.to_line_dict()["contents"]["contents"]
    assert all("hero" not in b for b in bubbles)  # 無 image fn → 全文字泡泡


def test_select_spec_returns_carousel(repo, catalog):
    from config.product_images import make_image_url_fn
    from services.conversation import ConversationService
    from services.order_service import OrderService

    conv = ConversationService(
        repo, catalog, OrderService(repo, catalog),
        product_image_url=make_image_url_fn("https://api-mongobot.rouqikong.com"),
    )
    conv.handle_text("U1", "下單")
    out = conv.handle_postback("U1", M.pb(act="spec", spec="10斤箱裝"))
    # 最後一則為 Flex carousel
    assert isinstance(out[-1], M.FlexMessage)
    assert out[-1].bubble["type"] == "carousel"
