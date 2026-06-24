import pytest

from domain.status import (
    IllegalTransition,
    OrderStatus,
    assert_transition,
    can_transition,
)


def test_happy_path_transitions():
    chain = [
        OrderStatus.PENDING_PAYMENT,
        OrderStatus.PAID_REPORTED,
        OrderStatus.PAID,
        OrderStatus.SHIPPED,
        OrderStatus.DONE,
    ]
    for src, dst in zip(chain, chain[1:]):
        assert can_transition(src, dst)


def test_pending_to_paid_reported():
    assert can_transition(OrderStatus.PENDING_PAYMENT, OrderStatus.PAID_REPORTED)


def test_done_cannot_revert():
    assert not can_transition(OrderStatus.DONE, OrderStatus.PENDING_PAYMENT)
    with pytest.raises(IllegalTransition):
        assert_transition(OrderStatus.DONE, OrderStatus.PENDING_PAYMENT)


def test_shipped_cannot_cancel():
    assert not can_transition(OrderStatus.SHIPPED, OrderStatus.CANCELLED)


def test_pending_can_cancel():
    assert can_transition(OrderStatus.PENDING_PAYMENT, OrderStatus.CANCELLED)
