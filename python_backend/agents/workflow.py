"""Pipeline orchestrator: Macro -> Signals -> Risk control -> Execution (+ validation and backtest)."""
import math
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from python_backend.agents.alpha_agent import AlphaAgent
from python_backend.agents.execution_agent import ExecutionAgent
from python_backend.agents.macro_agent import MacroAgent
from python_backend.agents.risk_agent import RiskAgent, ewma_scaled_returns
from python_backend.config import settings
from python_backend.services.backtest import walk_forward
from python_backend.services.indicators import MacroIndicatorService
from python_backend.services.market_data import MarketDataService, sanitize_tickers
from python_backend.services.news_data import NewsDataService
from python_backend.services.storage import Storage, session_id
from python_backend.services.validation import var_backtest


def to_jsonable(obj: Any) -> Any:
    """Convert numpy types and NaN/inf into valid JSON values (browsers reject NaN)."""
    if isinstance(obj, dict):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return to_jsonable(obj.tolist())
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        f = float(obj)
        return f if math.isfinite(f) else None
    return obj


class PortfolioOrchestrator:
    """Runs the stages in order and keeps the portfolio state (shares, cash) between two runs.

    The state is persisted in SQLite (when a storage is given) and the pipeline only recomputes when
    the underlying data changed (see `run_if_changed`).
    """

    def __init__(self, tickers: List[str], capital: Optional[float] = None, storage: Optional[Storage] = None,
                 market_service: Optional[MarketDataService] = None, news_service: Optional[NewsDataService] = None,
                 indicator_service: Optional[MacroIndicatorService] = None):
        self.tickers = sanitize_tickers(tickers, settings.max_tickers) or list(settings.default_tickers)
        self.capital = self._clean_capital(capital)
        self.session = session_id(self.tickers, self.capital)
        self.storage = storage
        self.market_service = market_service or MarketDataService(self.tickers, ttl_seconds=settings.market_ttl_seconds)
        self.news_service = news_service or NewsDataService(ttl_seconds=settings.news_ttl_seconds)
        self.indicator_service = indicator_service or MacroIndicatorService()

        self.macro_agent = MacroAgent()
        self.alpha_agent = AlphaAgent(forecaster=settings.forecaster, min_ic=settings.forecast_min_ic,
                                      optimizer=settings.optimizer, max_weight=settings.max_weight,
                                      shrinkage=settings.cov_shrinkage, tilt=settings.signal_tilt)
        self.risk_agent = RiskAgent(settings.max_cvar, settings.max_drawdown, settings.confidence_level,
                                    settings.ewma_lambda, settings.bootstrap_sims, settings.bootstrap_horizon)
        self.execution_agent = ExecutionAgent(settings.min_trade_weight, settings.commission_bps,
                                              settings.half_spread_bps, settings.default_adv_usd,
                                              settings.max_participation)

        # Portfolio state: whole shares per ticker and cash. Restored from the database if it exists.
        saved = storage.load_state(self.session) if storage else None
        self.positions: Dict[str, float] = {k: int(v) for k, v in saved["positions"].items()} if saved else {}
        self.cash: float = float(saved["cash"]) if saved else self.capital
        self.blotter: List[Dict[str, Any]] = []

        self.cycle = 0
        self.version: Optional[str] = None
        self.last_result: Optional[Dict[str, Any]] = None
        # Last values logged, so the event log only reports changes
        self._last_regime: Optional[str] = None
        self._last_status: Optional[str] = None
        self._last_source: Optional[str] = None
        self._last_forecast: Optional[str] = None

    @staticmethod
    def _clean_capital(capital: Optional[float]) -> float:
        """Clamp the invested amount between 1,000 and 1 billion (default comes from the config)."""
        try:
            value = float(capital) if capital is not None else settings.capital
        except (TypeError, ValueError):
            value = settings.capital
        if not math.isfinite(value):
            value = settings.capital
        return float(min(max(value, 1_000.0), 1_000_000_000.0))

    # ---------------------------------------------------------------- charts
    @staticmethod
    def _build_charts(market: Dict[str, Any], tickers: List[str], final_w: np.ndarray,
                      metrics: Dict[str, float], risk_contrib: np.ndarray) -> Dict[str, Any]:
        """Prepare the data series displayed by the dashboard charts."""
        R = market["returns_matrix"]                       # (T, N) simple returns
        dates = [str(d)[:10] for d in market["historical_df"].index[1:]]
        port = R @ final_w                                 # portfolio returns (cash included)

        # Equity curve and drawdown (decline from the running peak)
        equity = np.cumprod(1.0 + port)
        peak = np.maximum.accumulate(np.maximum(equity, 1.0))
        drawdown = equity / peak - 1.0

        # Cumulative performance, base 100 (in-sample: fixed final weights over the whole history)
        performance = {"Portfolio": (equity * 100).tolist()}
        for i, t in enumerate(tickers):
            performance[t] = (np.cumprod(1.0 + R[:, i]) * 100).tolist()

        # Histogram of daily returns, wide enough to show the VaR / CVaR markers
        var, cvar = metrics["binding_var"], metrics["binding_cvar"]
        lo = float(min(port.min(), -cvar, -var)) * 1.02
        hi = float(max(port.max(), 1e-6)) * 1.02
        if hi - lo < 1e-9:
            hi = lo + 1e-3
        counts, edges = np.histogram(port, bins=24, range=(lo, hi))

        # Correlation matrix
        if len(tickers) > 1:
            corr = np.nan_to_num(np.corrcoef(R.T), nan=0.0)
            np.fill_diagonal(corr, 1.0)
        else:
            corr = np.array([[1.0]])

        invested = float(final_w.sum())
        w_norm = final_w / invested if invested > 1e-9 else np.zeros(len(tickers))

        return {
            "dates": dates,
            "performance": performance,
            "drawdown": drawdown.tolist(),
            "histogram": {"edges": edges.tolist(), "counts": counts.tolist(), "var": var, "cvar": cvar},
            "correlation": {"tickers": tickers, "matrix": corr.round(4).tolist()},
            "risk_contribution": {t: {"weight": float(w_norm[i]), "risk": float(risk_contrib[i])}
                                  for i, t in enumerate(tickers)},
        }

    # ------------------------------------------------------------ validation
    def _var_backtests(self, port_returns: np.ndarray) -> List[Dict[str, Any]]:
        """Kupiec back-test of the VaR model on the portfolio returns, at 99% and 95%."""
        lam = settings.ewma_lambda

        def var_fn(window: np.ndarray, conf: float) -> float:
            cf = self.risk_agent.measure(window, conf)["cornish_fisher_var"]
            fhs = self.risk_agent.measure(ewma_scaled_returns(window, lam), conf)["historical_var"]
            return max(cf, fhs)  # same "most conservative" rule as the live limits

        return [var_backtest(port_returns, var_fn, c) for c in (0.99, 0.95)]

    def _backtest(self, market: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Walk-forward backtest of the construction rules (signals + optimizer + risk limits)."""
        dates = [str(d)[:10] for d in market["historical_df"].index[1:]]

        def weight_fn(lr_w: np.ndarray, R_w: np.ndarray) -> np.ndarray:
            w = self.alpha_agent.weights_from_window(lr_w)
            exposure = self.risk_agent.evaluate(R_w, w, 1.0, with_bootstrap=False)["final_exposure"]
            return w * exposure

        cost_bps = settings.commission_bps + settings.half_spread_bps + 1.0  # + ~1 bp of impact
        return walk_forward(market["log_returns_matrix"], market["returns_matrix"], dates, weight_fn,
                            settings.backtest_lookback, settings.backtest_rebalance, cost_bps)

    # ------------------------------------------------------------------- run
    def _data_version(self, market: Dict[str, Any]) -> str:
        return f"{market['version']}|{self.news_service.version}"

    def run_if_changed(self) -> Tuple[str, Optional[Dict[str, Any]]]:
        """Recompute only when the market data or the headlines changed since the last run.

        Returns (version, result). `result` is None when nothing changed (the caller keeps the last one).
        """
        market = self.market_service.get_latest_market_state(period=settings.history_period)
        headlines = self.news_service.fetch_latest_news()
        version = self._data_version(market)
        if version == self.version and self.last_result is not None:
            return version, None
        result = self._compute(market, headlines, version)
        self.version, self.last_result = version, result
        return version, result

    def run_pipeline(self) -> Dict[str, Any]:
        """Force one full computation (used by the REST endpoint and the tests)."""
        market = self.market_service.get_latest_market_state(period=settings.history_period)
        headlines = self.news_service.fetch_latest_news()
        version = self._data_version(market)
        result = self._compute(market, headlines, version)
        self.version, self.last_result = version, result
        return result

    def _compute(self, market: Dict[str, Any], headlines: List[Dict[str, str]], version: str) -> Dict[str, Any]:
        """One full cycle over the given data snapshot; returns a JSON-safe dict."""
        t0 = time.time()
        self.cycle += 1
        logs: List[Dict[str, Any]] = []

        def log(level: str, agent: str, msg: str) -> None:
            logs.append({"id": f"{self.cycle}-{len(logs)}", "level": level, "agentId": agent,
                         "timestamp": datetime.now().strftime("%H:%M:%S"), "message": msg})

        tickers: List[str] = market["tickers"]
        synthetic = market["data_source"] == "synthetic"

        # 1. Data ------------------------------------------------------------
        if market["data_source"] != self._last_source:
            if synthetic:
                log("WARNING", "system", f"Market data unavailable, using simulated data ({market['data_warning']}): "
                                         "order execution is disabled")
            else:
                log("INFO", "system", f"Market data loaded from yfinance (as of {market['as_of']})")
            self._last_source = market["data_source"]
        if market["missing_tickers"]:
            log("WARNING", "system", f"Ignored tickers (no data): {', '.join(market['missing_tickers'])}")

        # 2. Macro analysis --------------------------------------------------
        macro = self.macro_agent.analyze_sentiment(headlines, self.indicator_service.get_scores())
        regime = macro["market_regime"]
        if regime != self._last_regime:
            log("INFO" if regime != "RISK_OFF" else "WARNING", "macro",
                f"Market regime: {regime} (score {macro['macro_sentiment_score']:+.2f})")
            self._last_regime = regime

        # 3. Signal generation and portfolio construction ------------------
        lr = market["log_returns_matrix"]
        signals = self.alpha_agent.generate_signals(market)
        raw_weights, opt_info = self.alpha_agent.build_weights(signals, lr)
        best = max(signals["scores"], key=signals["scores"].get)
        worst = min(signals["scores"], key=signals["scores"].get)
        fstatus = signals["forecast"]["status"]
        if fstatus != self._last_forecast:
            log("INFO", "alpha", f"Forecast model {fstatus}: {signals['forecast']['reason']}")
            self._last_forecast = fstatus

        # 4. Risk control ----------------------------------------------------
        risk = self.risk_agent.evaluate(market["returns_matrix"], raw_weights, macro["exposure_multiplier"])
        exposure = risk["final_exposure"]
        final_w = raw_weights * exposure
        target = {t: float(w) for t, w in zip(tickers, final_w)}
        m = risk["metrics"]

        status = {"APPROVED": "APPROVED", "ADJUSTED": "ADJUSTED",
                  "REJECTED": "REJECTED_BY_RISK_MANAGER"}[risk["status"]]
        if status != self._last_status:
            lvl = {"APPROVED": "INFO", "ADJUSTED": "WARNING", "REJECTED_BY_RISK_MANAGER": "CRITICAL"}[status]
            log(lvl, "risk", f"Risk control: {status} (CVaR {m['binding_cvar']:.2%}, "
                             f"max drawdown {m['max_drawdown']:.2%}, exposure {exposure:.0%})")
            self._last_status = status

        # 5. Validation: walk-forward backtest and VaR back-test --------------
        port_returns = market["returns_matrix"] @ final_w
        backtest = self._backtest(market)
        var_tests = self._var_backtests(port_returns)

        # 6. Execution -------------------------------------------------------
        nav_before = self.execution_agent.nav(self.cash, self.positions, market["latest_prices"])
        execution = self.execution_agent.build_orders(
            target, self.positions, self.cash, market["latest_prices"], market["volatilities"],
            market["adv_usd"], allow_trading=not synthetic,
            blocked_reason="Simulated data: orders are not executed" if synthetic else "")
        stamp = datetime.now().strftime("%H:%M:%S")
        if execution["orders"]:
            self.positions, self.cash = self.execution_agent.apply_fills(execution["orders"], self.positions, self.cash)
            for o in execution["orders"]:
                self.blotter.insert(0, {**o, "time": stamp})
                log("INFO", "execution",
                    f"{o['side']} {o['shares']} {o['ticker']} @ {o['fill_price']} "
                    f"({o['slices']} slice(s), cost {o['expected_cost_bps']} bps)")
            if self.storage:
                self.storage.log_fills(self.session, execution["orders"])
        for w in execution["warnings"]:
            log("WARNING", "execution", w)
        self.blotter = self.blotter[:30]  # keep the 30 most recent fills
        nav = self.execution_agent.nav(self.cash, self.positions, market["latest_prices"])

        # Audit trail and state persistence
        weights_out = {t: round(w, 4) for t, w in target.items()}
        cash_w = max(0.0, 1.0 - float(final_w.sum()))
        if cash_w > 1e-4:
            weights_out["CASH"] = round(cash_w, 4)
        if self.storage:
            self.storage.log_decision(self.session, tickers, self.capital, status, regime, exposure,
                                      m["binding_cvar"], weights_out, risk["notes"])
            self.storage.save_state(self.session, self.cash, self.positions)

        # Portfolio statistics shown on the dashboard
        vol_ann = m["volatility"] * math.sqrt(252)
        sharpe = (m["mean_return"] * 252) / vol_ann if vol_ann > 1e-9 else 0.0
        log("INFO", "system", f"Cycle {self.cycle} completed in {int((time.time() - t0) * 1000)} ms "
                              f"| best signal {best}, weakest signal {worst}")

        # Allocation table: target amount and whole-share count per asset (based on the NAV before trading)
        allocation = []
        for t, w in sorted(target.items(), key=lambda kv: -kv[1]):
            price = market["latest_prices"][t]
            amount = w * nav_before
            allocation.append({"ticker": t, "weight": round(w, 4), "amount": round(amount, 2),
                               "shares": int(amount // price) if price > 0 else 0,
                               "price": round(price, 2), "score": signals["scores"][t]})
        invested_amount = float(sum(a["amount"] for a in allocation))
        charts = self._build_charts(market, tickers, final_w, m, np.array(opt_info["risk_contribution"]))
        holdings = [{"ticker": t, "shares": int(s), "value": round(s * market["latest_prices"].get(t, 0.0), 2)}
                    for t, s in sorted(self.positions.items())]

        # Status cards for the four stages
        agents = [
            {"id": "macro", "name": "Macro analysis", "type": "macro",
             "status": "running",
             "lastOutput": f"{regime} | score {macro['macro_sentiment_score']:+.2f} | "
                           f"{macro['n_headlines']} headlines"},
            {"id": "alpha", "name": "Signal generation", "type": "alpha", "status": "running",
             "lastOutput": f"{signals['model']} | top pick {best} ({signals['scores'][best]:+.2f})"},
            {"id": "risk", "name": "Risk control", "type": "risk",
             "status": {"APPROVED": "running", "ADJUSTED": "warning", "REJECTED": "error"}[risk["status"]],
             "lastOutput": f"{risk['status']} | CVaR {m['binding_cvar']:.2%}"},
            {"id": "execution", "name": "Order execution", "type": "execution",
             "status": "warning" if execution["blocked"] else ("running" if execution["orders"] else "idle"),
             "lastOutput": (execution["blocked_reason"] if execution["blocked"]
                            else f"{len(execution['orders'])} order(s) | turnover {execution['turnover']:.1%}"
                            if execution["orders"] else "Portfolio in line with target, no orders")},
        ]

        result = {
            "type": "result",
            # --- fields kept for API v1 compatibility ---
            "tickers_count": len(tickers),
            "proposed_weights": weights_out,
            "macro_regime": regime,
            "portfolio_cvar": round(m["binding_cvar"], 4),
            "risk_veto_approved": risk["approved"],
            "engine_used": risk["engine"],
            "status": status,
            # --- fields used by the dashboard ---
            "cycle": self.cycle,
            "data_version": version,
            "capital": self.capital,
            "allocation_base": round(nav_before, 2),
            "nav": round(nav, 2),
            "pnl": round(nav - self.capital, 2),
            "pnl_pct": round(nav / self.capital - 1.0, 6),
            "cash_balance": round(self.cash, 2),
            "allocation": allocation,
            "invested_amount": round(invested_amount, 2),
            "cash_amount": round(nav_before - invested_amount, 2),
            "holdings": holdings,
            "charts": charts,
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "latency_ms": int((time.time() - t0) * 1000),
            "tickers": tickers,
            "data_source": market["data_source"],
            "as_of": market["as_of"],
            "trading_enabled": not synthetic,
            "metrics": {
                "cvar": m["binding_cvar"], "var": m["binding_var"],
                "cvar_cornish_fisher": m["cornish_fisher_cvar"], "cvar_filtered": m["fhs_cvar"],
                "volatility": vol_ann, "sharpe": sharpe, "maxDrawdown": m["max_drawdown"],
                "skewness": m["skewness"], "kurtosis": m["kurtosis"], "exposure": exposure,
            },
            "macro": macro,
            "alpha": {"model": signals["model"], "scores": signals["scores"], "forecast": signals["forecast"],
                      "optimizer": opt_info["method"],
                      "raw_weights": {t: round(float(w), 4) for t, w in zip(tickers, raw_weights)}},
            "risk": {k: risk[k] for k in ("status", "approved", "final_exposure", "initial_cvar",
                                          "limits", "engine", "notes", "bootstrap")},
            "validation": {"var_backtests": var_tests, "forecast": signals["forecast"]},
            "backtest": backtest,
            "execution": {**execution, "blotter": self.blotter},
            "history": (self.storage.recent_decisions(8, self.session) if self.storage else []),
            "agents": agents,
            "logs": logs,
        }
        return to_jsonable(result)


if __name__ == "__main__":
    pod = PortfolioOrchestrator(["AAPL", "MSFT", "NVDA", "JPM", "GS", "XOM"], capital=250_000,
                                storage=Storage(":memory:"))
    res = pod.run_pipeline()
    print({k: v for k, v in res.items() if k not in ("logs", "agents", "execution", "macro", "alpha", "charts",
                                                      "backtest", "validation", "history", "risk")})
