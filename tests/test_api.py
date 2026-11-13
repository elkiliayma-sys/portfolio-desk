"""API tests (skipped when FastAPI / httpx are not installed)."""
import json

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from python_backend import api  # noqa: E402
from python_backend.config import settings  # noqa: E402
from python_backend.services.hub import PipelineHub  # noqa: E402
from python_backend.services.storage import Storage  # noqa: E402
from tests.helpers import FakeIndicators, FakeMarket, FakeNews  # noqa: E402
from python_backend.agents.workflow import PortfolioOrchestrator  # noqa: E402


def _factory(tickers, capital, storage=None):
    return PortfolioOrchestrator(tickers, capital, storage=storage, market_service=FakeMarket(tickers),
                                 news_service=FakeNews(), indicator_service=FakeIndicators())


@pytest.fixture(autouse=True)
def offline_hub(monkeypatch):
    """Use fake market data and a fresh hub / limiter for every test."""
    from python_backend.services.security import ConnectionCounter, SlidingWindowLimiter
    monkeypatch.setattr(api, "hub", PipelineHub(8, Storage(":memory:"), factory=_factory))
    monkeypatch.setattr(api, "rest_limiter", SlidingWindowLimiter(5, 60.0))
    monkeypatch.setattr(api, "ws_counter", ConnectionCounter(2))


client = TestClient(api.app)


def test_health():
    assert client.get("/api/health").json()["status"] == "online"


def test_optimize_returns_a_typed_result():
    r = client.post("/api/v1/optimize-portfolio", json={"tickers": ["AAPL", "MSFT", "NVDA"], "capital": 50000})
    assert r.status_code == 200
    body = r.json()
    assert body["type"] == "result" and body["capital"] == 50000 and body["backtest"] is not None


def test_invalid_input_is_rejected():
    assert client.post("/api/v1/optimize-portfolio", json={"tickers": ["!!!"], "capital": 1000}).status_code == 400


def test_rest_rate_limit():
    codes = [client.post("/api/v1/optimize-portfolio", json={"tickers": ["AAPL", "MSFT", "NVDA"]}).status_code
             for _ in range(7)]
    assert codes[:5] == [200] * 5 and codes[-1] == 429


def test_token_authentication(monkeypatch):
    monkeypatch.setattr(api, "_token_ok", lambda t: t == "secret")
    assert client.get("/api/v1/decisions").status_code == 401
    assert client.get("/api/v1/decisions", headers={"X-API-Key": "secret"}).status_code == 200


def test_websocket_sends_a_full_result_then_light_heartbeats():
    with client.websocket_connect("/ws/portfolio") as ws:
        first = json.loads(ws.receive_text())
        second = json.loads(ws.receive_text())
    assert first["type"] == "result" and "charts" in first
    assert second["type"] == "heartbeat" and "charts" not in second and len(json.dumps(second)) < 400


def test_websocket_echoes_the_request_id_after_a_configuration_change():
    with client.websocket_connect("/ws/portfolio") as ws:
        ws.receive_text()
        ws.send_text(json.dumps({"action": "set_tickers", "tickers": ["AAPL", "MSFT", "NVDA"],
                                 "capital": 20000, "request_id": "req-1"}))
        for _ in range(6):
            msg = json.loads(ws.receive_text())
            if msg.get("request_id") == "req-1" and msg["type"] == "result":
                assert msg["capital"] == 20000 and msg["tickers_count"] == 3
                return
    raise AssertionError("no result received for the new configuration")


def test_websocket_rejects_bad_input():
    with client.websocket_connect("/ws/portfolio") as ws:
        ws.receive_text()
        ws.send_text(json.dumps({"action": "set_tickers", "tickers": ["???"], "capital": 1000}))
        for _ in range(4):
            msg = json.loads(ws.receive_text())
            if "error" in msg:
                assert "ticker" in msg["error"].lower()
                return
    raise AssertionError("expected an error message")
