import pytest

from domain.order import Order, OrderItem
from domain.status import OrderStatus


def _seed_order(repo, user="U1", total=1100):
    return repo.create_order(
        Order(
            order_id="",
            line_user_id=user,
            customer_name="王小明",
            phone="0912000000",
            address="台北市",
            items=[OrderItem("10JIN_18", "10斤箱裝", "18粒裝", 1, 950)],
            shipping_fee=150,
            total=total,
        )
    )


def test_report_with_order_id_amount_match(services):
    repo, pay = services["repo"], services["payments"]
    o = _seed_order(repo)
    out = pay.begin_or_report("U1", f"回報 {o.order_id} 12345 1100")
    assert "待我們對帳" in out[0].text
    got = repo.get_order(o.order_id)
    assert got.status == OrderStatus.PAID_REPORTED
    assert got.pay_last5 == "12345"
    assert got.pay_amount == 1100


def test_report_amount_mismatch_flagged(services):
    repo, pay = services["repo"], services["payments"]
    o = _seed_order(repo, total=1100)
    out = pay.begin_or_report("U1", f"回報 {o.order_id} 12345 999")
    assert "不符" in out[0].text
    got = repo.get_order(o.order_id)
    assert got.status == OrderStatus.PAID_REPORTED  # 仍記錄回報
    assert "待確認" in got.note  # 不靜默通過


def test_report_multiple_pending_requires_order_id(services):
    repo, pay = services["repo"], services["payments"]
    _seed_order(repo)
    _seed_order(repo)
    out = pay.begin_or_report("U1", "回報 12345 1100")
    assert "多筆" in out[0].text or "訂單編號" in out[0].text


def test_report_no_pending(services):
    pay = services["payments"]
    out = pay.begin_or_report("U1", "回報 12345 1100")
    assert "查無待付款" in out[0].text


def test_report_unique_pending_no_id(services):
    repo, pay = services["repo"], services["payments"]
    o = _seed_order(repo)
    out = pay.begin_or_report("U1", "回報 12345 1100")
    assert "待我們對帳" in out[0].text
    assert repo.get_order(o.order_id).status == OrderStatus.PAID_REPORTED


def test_report_unknown_order_id(services):
    repo, pay = services["repo"], services["payments"]
    _seed_order(repo)
    out = pay.begin_or_report("U1", "回報 M999999-999 12345 1100")
    assert "查無此訂單" in out[0].text


def test_begin_report_prompts_when_no_payload(services):
    pay = services["payments"]
    out = pay.begin_or_report("U1", "回報")
    assert pay.is_awaiting("U1")
    assert "末五碼" in out[0].text
