"""Macro market indicators (VIX, equity trend, yield curve) used by the macro analysis.

Each indicator is turned into a score in [-1, +1] where positive means "favorable to risk-taking".
If the data cannot be downloaded the indicator is simply missing (None) and the macro stage
relies on the remaining components.
"""
import logging
import threading
import time
from typing import Dict, Optional

import numpy as np
import pandas as pd

try:
    import yfinance as yf
except Exception:  # pragma: no cover
    yf = None

logger = logging.getLogger("portfolio.indicators")


def vix_score(vix: pd.Series) -> Optional[float]:
    """Low VIX relative to its own 1-year history -> positive score (percentile based)."""
    vix = vix.dropna()
    if len(vix) < 60:
        return None
    window = vix.tail(252)
    percentile = float((window < window.iloc[-1]).mean())   # 0 = calmest, 1 = most stressed
    return 1.0 - 2.0 * percentile


def trend_score(index_prices: pd.Series) -> Optional[float]:
    """Distance of the equity index to its 200-day average, squashed by tanh."""
    p = index_prices.dropna()
    if len(p) < 200:
        return None
    ratio = float(p.iloc[-1] / p.tail(200).mean() - 1.0)
    return float(np.tanh(ratio * 10.0))


def curve_score(ten_year: pd.Series, three_month: pd.Series) -> Optional[float]:
    """10-year minus 3-month yield (in %, as quoted by Yahoo). An inverted curve is a warning sign."""
    a, b = ten_year.dropna(), three_month.dropna()
    if len(a) == 0 or len(b) == 0:
        return None
    spread = float(a.iloc[-1] - b.iloc[-1])
    return float(np.tanh(spread / 1.0))


class MacroIndicatorService:
    """Downloads the indicator series (with a cache) and converts them into scores."""

    SYMBOLS = {"vix": "^VIX", "equity": "^GSPC", "ten_year": "^TNX", "three_month": "^IRX"}

    def __init__(self, ttl_seconds: int = 900):
        self.ttl_seconds = ttl_seconds
        self._cache: Dict[str, Optional[float]] = {}
        self._cache_ts = 0.0
        self._lock = threading.Lock()

    def _download(self, symbol: str) -> Optional[pd.Series]:
        """Close prices of one symbol, or None if unavailable."""
        if yf is None:
            return None
        try:
            data = yf.download(symbol, period="2y", interval="1d", progress=False, auto_adjust=True)
            if data is None or len(data) == 0:
                return None
            close = data["Close"]
            if isinstance(close, pd.DataFrame):
                close = close.iloc[:, 0]
            return close
        except Exception as exc:
            logger.warning("Indicator %s unavailable: %s", symbol, exc)
            return None

    def get_scores(self) -> Dict[str, Optional[float]]:
        """Return {'vix': s, 'trend': s, 'curve': s}; a value is None when its data is unavailable."""
        with self._lock:
            if self._cache and time.time() - self._cache_ts < self.ttl_seconds:
                return dict(self._cache)

        series = {k: self._download(sym) for k, sym in self.SYMBOLS.items()}
        scores: Dict[str, Optional[float]] = {
            "vix": vix_score(series["vix"]) if series["vix"] is not None else None,
            "trend": trend_score(series["equity"]) if series["equity"] is not None else None,
            "curve": (curve_score(series["ten_year"], series["three_month"])
                      if series["ten_year"] is not None and series["three_month"] is not None else None),
        }
        with self._lock:
            self._cache, self._cache_ts = dict(scores), time.time()
        return scores
