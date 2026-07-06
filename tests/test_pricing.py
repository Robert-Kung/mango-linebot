from domain.pricing import build_item, quote_order


def test_catalog_has_11_skus(catalog):
    assert len(catalog.products) == 11
    assert set(catalog.specs()) == {"10斤箱裝", "5斤禮盒裝"}


def test_one_box_fee(catalog):
    q = quote_order([build_item(catalog, "10JIN_18", 1)], catalog)
    assert q.boxes == 1
    assert q.shipping_fee == 150
    assert q.items_subtotal == 950
    assert q.total == 1100


def test_two_boxes_fee(catalog):
    items = [build_item(catalog, "5JIN_12", 1), build_item(catalog, "10JIN_18", 1)]
    q = quote_order(items, catalog)
    assert q.boxes == 2
    assert q.shipping_fee == 250
    assert q.total == 380 + 950 + 250


def test_three_boxes_additive(catalog):
    q = quote_order([build_item(catalog, "5JIN_14", 3)], catalog)
    assert q.boxes == 3
    assert q.shipping_fee == 250 + 150


def test_four_boxes_additive(catalog):
    q = quote_order([build_item(catalog, "5JIN_14", 4)], catalog)
    assert q.boxes == 4
    assert q.shipping_fee == 250 * 2


def test_large_quantity_additive(catalog):
    q = quote_order([build_item(catalog, "5JIN_14", 20)], catalog)
    assert q.boxes == 20
    assert q.shipping_fee == 250 * 10
    assert q.total == 280 * 20 + 2500


def test_unknown_sku_raises(catalog):
    import pytest

    with pytest.raises(KeyError):
        build_item(catalog, "NOPE", 1)
