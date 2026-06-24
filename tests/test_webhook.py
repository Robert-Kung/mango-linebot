import base64
import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient

from main import create_app


class _Settings:
    line_channel_secret = "test-secret"


class _RecordingDispatcher:
    def __init__(self):
        self.events = []

    def process_event(self, event):
        self.events.append(event)


@pytest.fixture
def disp():
    return _RecordingDispatcher()


@pytest.fixture
def client(disp):
    app = create_app(settings=_Settings(), dispatcher=disp)
    return TestClient(app)


def _sign(body: bytes, secret: str) -> str:
    return base64.b64encode(
        hmac.new(secret.encode(), body, hashlib.sha256).digest()
    ).decode()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_valid_signature_dispatches(client, disp):
    body = json.dumps({"events": [{"type": "message"}]}).encode()
    sig = _sign(body, "test-secret")
    r = client.post("/webhook", content=body, headers={"X-Line-Signature": sig})
    assert r.status_code == 200
    assert len(disp.events) == 1


def test_forged_signature_rejected(client, disp):
    body = json.dumps({"events": [{"type": "message"}]}).encode()
    r = client.post("/webhook", content=body, headers={"X-Line-Signature": "wrong"})
    assert r.status_code == 400
    assert disp.events == []


def test_missing_signature_rejected(client, disp):
    r = client.post("/webhook", content=b"{}")
    assert r.status_code == 400
    assert disp.events == []
