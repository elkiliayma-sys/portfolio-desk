import json

from python_backend.agents.workflow import PortfolioOrchestrator
from python_backend.services.hub import PipelineHub
from python_backend.services.storage import Storage
from tests.helpers import FakeIndicators, FakeMarket, FakeNews

TICKERS = ["AAPL", "MSFT", "NVDA", "JPM", "GS"]


def _orch(source="yfinance", storage=None, capital=100_000, market=None):
    market = market or FakeMarket(TICKERS, source)
    return PortfolioOrchestrator(TICKERS, capital, storage=storage, market_service=market,
                                 news_service=FakeNews(), indicator_service=FakeIndicators())


def test_result_is_valid_json_with_every_section():
    r = _orch().run_pipeline()
    json.dumps(r, allow_nan=False)
    for key in ("metrics", "allocation", "charts", "backtest", "validation", "execution", "alpha", "macro", "risk"):
        assert r[key] is not None, key
    assert abs(sum(r["proposed_weights"].values()) - 1.0) < 1e-3
    assert r["alpha"]["optimizer"] == "risk_parity_tilt"
    assert r["risk"]["bootstrap"]["n_sims"] > 0
    assert len(r["validation"]["var_backtests"]) == 2


def test_the_pipeline_only_recomputes_when_the_data_changed():
    pod = _orch()
    v1, r1 = pod.run_if_changed()
    v2, r2 = pod.run_if_changed()
    assert r1 is not None and r2 is None and v1 == v2 and pod.cycle == 1


def test_first_run_buys_and_accounting_balances():
    r = _orch().run_pipeline()
    assert r["trading_enabled"] and len(r["execution"]["orders"]) > 0
    assert r["cash_balance"] >= 0
    assert r["nav"] < 100_000 and abs(100_000 - r["nav"] - r["execution"]["estimated_cost_usd"]) < 300  # only costs lost


def test_simulated_data_never_trades():
    r = _orch(source="synthetic").run_pipeline()
    assert r["execution"]["blocked"] and r["execution"]["orders"] == [] and r["trading_enabled"] is False
    assert r["nav"] == 100_000 and r["cash_balance"] == 100_000


def test_state_and_audit_trail_are_persisted_and_restored():
    store = Storage(":memory:")
    market = FakeMarket(TICKERS)
    first = _orch(storage=store, market=market)
    r1 = first.run_pipeline()
    assert len(store.recent_decisions(10)) == 1 and len(store.recent_fills(50)) == len(r1["execution"]["orders"])
    second = _orch(storage=store, market=market)                     # a "restart"
    assert second.positions == first.positions and abs(second.cash - first.cash) < 1e-6
    r2 = second.run_pipeline()
    assert r2["execution"]["orders"] == []                           # already invested: nothing to trade


def test_forecast_model_is_validated_and_reported():
    f = _orch().run_pipeline()["alpha"]["forecast"]
    assert f["status"] in ("accepted", "rejected") and f["n_obs"] > 100 and f["ic_forecast"] is not None


def test_hub_shares_one_session_and_computes_once():
    calls = []

    def factory(tickers, capital, storage=None):
        calls.append(1)
        return _orch(capital=capital)

    hub = PipelineHub(2, None, factory=factory)
    a = hub.get_session(TICKERS, 100_000)
    b = hub.get_session(list(reversed(TICKERS)), 100_000)
    assert a is b and len(calls) == 1
    _, r1 = hub.refresh(a)
    _, r2 = hub.refresh(b)
    assert r1 is r2 and a.orch.cycle == 1
    hub.get_session(["AAPL"], 1000)
    hub.get_session(["GS"], 1000)
    assert len(hub) == 2                                           # least recently used session evicted
