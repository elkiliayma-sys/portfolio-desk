"""Market data service: downloads prices and volumes and prepares return series.

Falls back to simulated data when the network (or yfinance) is unavailable, so the application
always has something to work with. Simulated data is clearly flagged (`data_source`), and the
execution stage refuses to trade on it.
"""
import hashlib
import logging
import re
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

try:  # yfinance is optional: without it (or without network) we use simulated data
    import yfinance as yf
except Exception:  # pragma: no cover
    yf = None

logger = logging.getLogger("portfolio.market")

_TICKER_RE = re.compile(r"^[A-Z0-9.\-\^=]{1,12}$")

# Cache shared by all sessions: (tickers, period) -> (timestamp, market state)
_CACHE: Dict[Tuple[Tuple[str, ...], str], Tuple[float, Dict[str, Any]]] = {}
_CACHE_LOCK = threading.Lock()


def clear_cache() -> None:
    """Empty the shared cache (used by tests)."""
    with _CACHE_LOCK:
        _CACHE.clear()


def sanitize_tickers(tickers: List[str], max_tickers: int = 20) -> List[str]:
    """Normalize, validate and de-duplicate a list of tickers (order is preserved)."""
    clean: List[str] = []
    for t in tickers:
        t = str(t).strip().upper()
        if _TICKER_RE.match(t) and t not in clean:
            clean.append(t)
    return clean[:max_tickers]


class MarketDataService:
    """Fetches and prepares price histories for a list of tickers."""

    def __init__(self, tickers: List[str], ttl_seconds: int = 300):
        self.tickers = list(tickers)
        self.ttl_seconds = ttl_seconds

    # ------------------------------------------------------------------ data
    def fetch_historical_data(self, period: str = "2y", interval: str = "1d") -> Tuple[pd.DataFrame, pd.DataFrame]:
        """Adjusted close prices and share volumes. Columns are the tickers actually retrieved."""
        if yf is None:
            raise RuntimeError("yfinance is not installed")
        data = yf.download(
            self.tickers, period=period, interval=interval,
            progress=False, auto_adjust=True, threads=True,
        )
        if data is None or len(data) == 0:
            raise RuntimeError("yfinance returned an empty DataFrame")

        if isinstance(data.columns, pd.MultiIndex):
            prices = data["Close"]
            volume = data["Volume"] if "Volume" in data.columns.get_level_values(0) else None
        else:  # single ticker with older yfinance versions
            prices = data[["Close"]]
            prices.columns = [self.tickers[0]]
            volume = data[["Volume"]] if "Volume" in data.columns else None
            if volume is not None:
                volume.columns = [self.tickers[0]]

        if isinstance(prices, pd.Series):
            prices = prices.to_frame(self.tickers[0])

        # Drop tickers without any data, then keep only the days where all assets traded.
        prices = prices.dropna(axis=1, how="all").dropna(how="any")
        prices = prices[[t for t in self.tickers if t in prices.columns]]
        if volume is None:
            volume = pd.DataFrame(np.nan, index=prices.index, columns=prices.columns)
        volume = volume.reindex(index=prices.index, columns=prices.columns)
        return prices, volume

    def _synthetic_data(self, days: int = 504) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """Simulated prices and volumes (market factor + idiosyncratic noise) used when offline."""
        seed = int(hashlib.md5(",".join(self.tickers).encode()).hexdigest()[:8], 16)
        rng = np.random.default_rng(seed)
        n = len(self.tickers)
        market = rng.normal(0.0004, 0.010, days)
        betas = rng.uniform(0.6, 1.4, n)
        idio_vol = rng.uniform(0.006, 0.015, n)
        drifts = rng.normal(0.0003, 0.0004, n)
        rets = market[:, None] * betas[None, :] + rng.normal(0, 1, (days, n)) * idio_vol + drifts
        # Occasional negative shocks give fat tails (non-zero skewness and kurtosis)
        shocks = rng.random((days, n)) < 0.01
        rets = rets + shocks * rng.normal(-0.03, 0.02, (days, n))
        start = rng.uniform(50, 400, n)
        prices = start * np.exp(np.cumsum(rets, axis=0))
        base_vol = rng.uniform(5e6, 6e7, n)  # shares per day
        volume = base_vol * np.exp(rng.normal(0, 0.25, (days, n)))
        idx = pd.date_range(end=pd.Timestamp.today().normalize(), periods=days, freq="D")
        return (pd.DataFrame(prices, index=idx, columns=self.tickers),
                pd.DataFrame(volume, index=idx, columns=self.tickers))

    @staticmethod
    def calculate_log_returns(prices_df: pd.DataFrame) -> pd.DataFrame:
        """Log returns: r_t = ln(P_t / P_{t-1})."""
        return np.log(prices_df / prices_df.shift(1)).dropna()

    # ----------------------------------------------------------------- state
    def get_latest_market_state(self, period: str = "2y") -> Dict[str, Any]:
        """Return a snapshot (prices, returns, covariance, ADV...) used by the pipeline stages.

        The snapshot carries a `version` computed from its CONTENT (last date and latest prices), so a
        refresh that downloads identical data keeps the same version and nothing is recomputed downstream.
        """
        key = (tuple(self.tickers), period)
        now = time.time()
        with _CACHE_LOCK:
            cached = _CACHE.get(key)
            if cached and now - cached[0] < self.ttl_seconds:
                return cached[1]

        source = "yfinance"
        warning: Optional[str] = None
        try:
            prices, volume = self.fetch_historical_data(period=period)
            if len(prices) < 40 or prices.shape[1] == 0:
                raise RuntimeError(f"not enough history ({len(prices)} rows)")
        except Exception as exc:
            logger.warning("Market data unavailable (%s) -> using simulated data", exc)
            warning = str(exc)
            prices, volume = self._synthetic_data()
            source = "synthetic"

        missing = [t for t in self.tickers if t not in prices.columns]
        tickers = list(prices.columns)

        log_returns = self.calculate_log_returns(prices)
        simple_returns = np.expm1(log_returns)  # simple returns: what a portfolio actually earns

        # Average daily traded value over the last 20 days (USD). Falls back to a constant if unknown.
        dollar_volume = (prices * volume).tail(20).mean()
        adv = {t: float(dollar_volume[t]) if np.isfinite(dollar_volume[t]) and dollar_volume[t] > 0
               else float("nan") for t in tickers}

        latest_prices = {t: float(prices[t].iloc[-1]) for t in tickers}
        content = f"{source}|{prices.index[-1]}|" + ",".join(f"{t}:{latest_prices[t]:.6f}" for t in tickers)
        state = {
            "version": hashlib.md5(content.encode()).hexdigest()[:12],
            "tickers": tickers,
            "missing_tickers": missing,
            "data_source": source,
            "data_warning": warning,
            "as_of": str(prices.index[-1])[:10],
            "latest_prices": latest_prices,
            "adv_usd": adv,
            "mean_returns": {t: float(v) for t, v in log_returns.mean().items()},
            "volatilities": {t: float(v) for t, v in log_returns.std().items()},
            "log_returns_df": log_returns,
            "returns_matrix": simple_returns.to_numpy(),   # (T, N), columns follow `tickers`
            "log_returns_matrix": log_returns.to_numpy(),
            "cov_matrix": log_returns.cov().to_numpy(),
            "historical_df": prices,
        }
        with _CACHE_LOCK:
            _CACHE[key] = (now, state)
        return state


if __name__ == "__main__":
    svc = MarketDataService(["AAPL", "MSFT", "NVDA", "JPM", "GS"])
    st = svc.get_latest_market_state()
    print(st["data_source"], st["tickers"], st["returns_matrix"].shape, st["adv_usd"])
