import pytest

from adapters.db.sqlite_repo import SqliteRepository
from config.catalog import load_catalog
from services.conversation import ConversationService
from services.dispatcher import Dispatcher
from services.order_service import OrderService
from services.payment_service import PaymentService


@pytest.fixture
def catalog():
    return load_catalog()


@pytest.fixture
def repo():
    return SqliteRepository(":memory:")


class FakeLineClient:
    """記錄 reply/push；可設定 push 失敗以測試補送。"""

    def __init__(self):
        self.replies = []  # (reply_token, messages)
        self.pushes = []   # (to, messages)
        self.push_should_fail = False

    def reply(self, reply_token, messages):
        self.replies.append((reply_token, messages))

    def push(self, to, messages):
        if self.push_should_fail:
            raise RuntimeError("push failed")
        self.pushes.append((to, messages))


@pytest.fixture
def line():
    return FakeLineClient()


@pytest.fixture
def services(repo, catalog):
    orders = OrderService(repo, catalog)
    payments = PaymentService(repo, bank_info_display="玉山(808) 1234-567-890")
    conv = ConversationService(repo, catalog, orders, payments)
    return {"orders": orders, "payments": payments, "conversation": conv, "repo": repo}


@pytest.fixture
def dispatcher(services, line):
    return Dispatcher(services["conversation"], line)
