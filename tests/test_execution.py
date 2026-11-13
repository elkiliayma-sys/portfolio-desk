from python_backend.agents.execution_agent import ExecutionAgent

PX = {"AAPL": 200.0, "MSFT": 400.0}
VOL = {"AAPL": 0.015, "MSFT": 0.012}
ADV = {"AAPL": 5e9, "MSFT": 4e9}


def _build(agent, target, positions, cash, **kw):
    return agent.build_orders(target, positions, cash, PX, VOL, kw.pop("adv", ADV), **kw)


def test_fills_are_worse_than_the_quoted_price_and_costs_are_charged():
    out = _build(ExecutionAgent(), {"AAPL": 0.5, "MSFT": 0.5}, {}, 100_000.0)
    for o in out["orders"]:
        assert o["fill_price"] > o["price"] and o["fees_usd"] > 0 and o["commission_usd"] > 0
    assert out["estimated_cost_usd"] > 0


def test_accounting_is_consistent_nav_drops_by_the_fees():
    agent = ExecutionAgent()
    out = _build(agent, {"AAPL": 0.5, "MSFT": 0.5}, {}, 100_000.0)
    pos, cash = agent.apply_fills(out["orders"], {}, 100_000.0)
    nav = agent.nav(cash, pos, PX)
    assert cash >= 0 and 100_000.0 - nav > 0
    assert abs((100_000.0 - nav) - out["estimated_cost_usd"]) < 250  # = fees (+ whole-share rounding)


def test_no_orders_when_the_portfolio_is_already_aligned():
    agent = ExecutionAgent()
    out = _build(agent, {"AAPL": 0.5, "MSFT": 0.5}, {}, 100_000.0)
    pos, cash = agent.apply_fills(out["orders"], {}, 100_000.0)
    assert _build(agent, {"AAPL": 0.5, "MSFT": 0.5}, pos, cash)["orders"] == []


def test_sells_come_before_buys_and_free_the_cash_for_them():
    agent = ExecutionAgent()
    out = _build(agent, {"MSFT": 1.0}, {"AAPL": 500}, 0.0)         # fully invested in AAPL, switch to MSFT
    sides = [o["side"] for o in out["orders"]]
    assert sides[0] == "SELL" and "BUY" in sides
    pos, cash = agent.apply_fills(out["orders"], {"AAPL": 500}, 0.0)
    assert cash >= -1e-6 and "AAPL" not in pos


def test_a_buy_is_shrunk_to_the_available_cash():
    agent = ExecutionAgent()
    out = _build(agent, {"AAPL": 5.0}, {}, 10_000.0)               # asks for 5x the capital
    pos, cash = agent.apply_fills(out["orders"], {}, 10_000.0)
    assert cash >= -1e-6 and pos["AAPL"] <= 50


def test_blocked_trading_returns_no_orders():
    out = _build(ExecutionAgent(), {"AAPL": 1.0}, {}, 10_000.0, allow_trading=False, blocked_reason="simulated")
    assert out["blocked"] and out["orders"] == [] and out["blocked_reason"] == "simulated"


def test_large_order_triggers_a_participation_warning():
    out = _build(ExecutionAgent(), {"AAPL": 1.0}, {}, 100_000.0, adv={"AAPL": 500_000.0})
    assert any("average daily volume" in w for w in out["warnings"])


def test_thin_market_costs_more_than_a_liquid_one():
    liquid = _build(ExecutionAgent(), {"AAPL": 1.0}, {}, 100_000.0, adv={"AAPL": 5e9})["orders"][0]
    thin = _build(ExecutionAgent(), {"AAPL": 1.0}, {}, 100_000.0, adv={"AAPL": 2e6})["orders"][0]
    assert thin["slippage_bps"] > liquid["slippage_bps"]
