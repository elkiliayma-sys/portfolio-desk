"""Test doubles: the pipeline must never touch the network during tests."""
from typing import Dict, List, Optional

from python_backend.services.market_data import MarketDataService


class FakeMarket(MarketDataService):
    """Deterministic market data. `source` can pretend the data is real ('yfinance') or simulated."""

    def __init__(self, tickers: List[str], source: str = "yfinance"):
        super().__init__(tickers)
        self.source = source
        self._state: Optional[dict] = None

    def get_latest_market_state(self, period: str = "2y") -> dict:
        if self._state is None:
            prices, volume = self._synthetic_data()
            lr = self.calculate_log_returns(prices)
            import numpy as np
            adv = (prices * volume).tail(20).mean()
            self._state = {
                "version": "v1", "tickers": list(prices.columns), "missing_tickers": [],
                "data_source": self.source, "data_warning": None, "as_of": str(prices.index[-1])[:10],
                "latest_prices": {t: float(prices[t].iloc[-1]) for t in prices.columns},
                "adv_usd": {t: float(adv[t]) for t in prices.columns},
                "mean_returns": {t: float(v) for t, v in lr.mean().items()},
                "volatilities": {t: float(v) for t, v in lr.std().items()},
                "log_returns_df": lr, "returns_matrix": np.expm1(lr).to_numpy(),
                "log_returns_matrix": lr.to_numpy(), "cov_matrix": lr.cov().to_numpy(),
                "historical_df": prices,
            }
        return self._state


class FakeNews:
    version = "0"

    def fetch_latest_news(self, limit_per_feed: int = 8) -> List[Dict[str, str]]:
        return []


class FakeIndicators:
    def get_scores(self) -> Dict[str, Optional[float]]:
        return {"vix": 0.2, "trend": 0.1, "curve": None}
