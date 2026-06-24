import pytest

from adapters.db.order_id import make_order_id
from adapters.db.sqlite_repo import SqliteRepository
from domain.order import Order, OrderItem
from domain.status import IllegalTransition, OrderStatus


@pytest.fixture
def repo():
    return SqliteRepository(":memory:")


def _make_order(user="U1"):
    return Order(
        order_id="",
        line_user_id=user,
        customer_name="王小明",
        phone="0912000000",
        address="台北市信義區",
        items=[OrderItem("10JIN_18", "10斤箱裝", "18粒裝", 1, 950)],
        shipping_fee=150,
        total=1100,
    )


def test_order_id_format():
    assert make_order_id("260624", 1) == "M260624-001"
    assert make_order_id("260624", 42) == "M260624-042"


def test_create_assigns_sequential_ids(repo):
    o1 = repo.create_order(_make_order())
    o2 = repo.create_order(_make_order())
    assert o1.order_id.endswith("-001")
    assert o2.order_id.endswith("-002")
    assert o1.order_id != o2.order_id
    assert o1.created_at is not None


def test_get_and_list_by_user(repo):
    repo.create_order(_make_order("U1"))
    repo.create_order(_make_order("U2"))
    assert len(repo.list_orders_by_user("U1")) == 1
    assert len(repo.list_orders_by_user("U2")) == 1


def test_pending_payment_filter(repo):
    o = repo.create_order(_make_order())
    assert len(repo.list_pending_payment("U1")) == 1
    repo.update_status(o.order_id, OrderStatus.CANCELLED)
    assert repo.list_pending_payment("U1") == []


def test_illegal_transition_rejected(repo):
    o = repo.create_order(_make_order())
    repo.update_status(o.order_id, OrderStatus.PAID_REPORTED)
    repo.update_status(o.order_id, OrderStatus.PAID)
    repo.update_status(o.order_id, OrderStatus.SHIPPED)
    repo.update_status(o.order_id, OrderStatus.DONE)
    with pytest.raises(IllegalTransition):
        repo.update_status(o.order_id, OrderStatus.PENDING_PAYMENT)


def test_mark_shipped_notified_is_once(repo):
    o = repo.create_order(_make_order())
    assert repo.mark_shipped_notified(o.order_id, "2026-06-24T10:00:00+08:00") is True
    # 第二次同筆不再取得通知權
    assert repo.mark_shipped_notified(o.order_id, "2026-06-24T11:00:00+08:00") is False
    assert repo.get_order(o.order_id).shipped_notified_at == "2026-06-24T10:00:00+08:00"


def test_update_fields_whitelist(repo):
    o = repo.create_order(_make_order())
    repo.update_fields(o.order_id, pay_last5="12345", pay_amount=1100)
    got = repo.get_order(o.order_id)
    assert got.pay_last5 == "12345"
    assert got.pay_amount == 1100
    with pytest.raises(ValueError):
        repo.update_fields(o.order_id, total=999)


def test_session_roundtrip(repo):
    repo.save_session("U1", "SELECT_SPEC", {"items": []})
    s = repo.get_session("U1")
    assert s["step"] == "SELECT_SPEC"
    repo.clear_session("U1")
    assert repo.get_session("U1") is None
