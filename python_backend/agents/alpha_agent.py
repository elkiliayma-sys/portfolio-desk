"""Signal stage: scores each asset, validates the forecast model out-of-sample and builds weights."""
import logging
from typing import Any, Dict, Optional, Tuple

import numpy as np

from python_backend.models.forecasters import make_forecaster
from python_backend.models.optimizer import build_weights, cap_weights  # noqa: F401  (cap_weights re-exported)
from python_backend.services.validation import validate_forecaster

logger = logging.getLogger("portfolio.alpha")


def _zscore(x: np.ndarray) -> np.ndarray:
    """Cross-sectional z-score (zeros if all values are identical)."""
    sd = x.std()
    return (x - x.mean()) / sd if sd > 1e-12 else np.zeros_like(x)


def classic_scores(lr: np.ndarray) -> np.ndarray:
    """Momentum (up to 60 days) blended with 5-day mean reversion, squashed to [-1, 1]."""
    T = lr.shape[0]
    mom = lr[-min(60, max(T - 1, 1)):].sum(axis=0)   # momentum: cumulative return over ~60 days
    rev = -lr[-5:].sum(axis=0)                        # mean reversion: fade the last 5 days
    return np.tanh(0.7 * _zscore(mom) + 0.3 * _zscore(rev))


class AlphaAgent:
    """Combines classic factors with a forecast model that is only used if it proves useful out-of-sample."""

    def __init__(self, forecaster: str = "lstm", min_ic: float = 0.01, optimizer: str = "risk_parity_tilt",
                 max_weight: float = 0.30, shrinkage: float = 0.2, tilt: float = 1.0, seq_len: int = 20):
        self.forecaster_kind = forecaster
        self.min_ic = min_ic
        self.optimizer = optimizer
        self.max_weight = max_weight
        self.shrinkage = shrinkage
        self.tilt = tilt
        self.seq_len = seq_len
        self._cache: Dict[Tuple, Dict[str, Any]] = {}   # forecast + validation, one entry per dataset

    # ------------------------------------------------------------- forecast
    def _forecast(self, lr: np.ndarray, key: Tuple) -> Dict[str, Any]:
        """Validate the forecaster walk-forward, and (only if accepted) fit it on all data and predict."""
        if key in self._cache:
            return self._cache[key]
        T, N = lr.shape
        n_assets = N
        info: Dict[str, Any] = {"kind": self.forecaster_kind, "status": "disabled", "scores": None}

        if self.forecaster_kind == "none":
            info["reason"] = "disabled by configuration"
        else:
            try:
                def make():
                    return make_forecaster(self.forecaster_kind, n_assets, self.seq_len)

                val = validate_forecaster(make, classic_scores, lr, seq_len=self.seq_len)
                info.update({"ic_forecast": val["ic_forecast"], "ic_baseline": val["ic_baseline"],
                             "n_obs": val["n_obs"], "folds": val["folds"]})
                if val["ic_forecast"] is None:
                    info.update(status="unavailable", reason=val.get("reason", "validation not possible"))
                elif val["ic_forecast"] >= self.min_ic and val["ic_forecast"] > val["ic_baseline"]:
                    # Accepted: fit on the whole history and predict tomorrow's cross-section.
                    mu, sd = lr.mean(0), lr.std(0) + 1e-9
                    z = (lr - mu) / sd
                    model = make().fit(z)
                    pred = model.predict(z[-self.seq_len:])
                    info.update(status="accepted", scores=np.tanh(_zscore(np.asarray(pred, dtype=float))),
                                reason="out-of-sample IC beats the classic signals")
                else:
                    info.update(status="rejected",
                                reason="out-of-sample IC does not beat the classic signals")
                info["kind"] = type(make()).__name__.replace("Forecaster", "").lower()
            except Exception as exc:
                logger.warning("Forecast model unavailable: %s", exc)
                info.update(status="unavailable", reason=str(exc))

        self._cache.clear()   # keep a single dataset in memory
        self._cache[key] = info
        return info

    # --------------------------------------------------------------- signals
    def generate_signals(self, market_state: Dict[str, Any]) -> Dict[str, Any]:
        """Return one score in [-1, 1] per asset (higher = more attractive) plus the forecast diagnostics."""
        tickers = market_state["tickers"]
        lr = market_state["log_returns_matrix"]  # (T, N)
        classic = classic_scores(lr)

        key = (tuple(tickers), market_state["as_of"], lr.shape[0])
        fc = self._forecast(lr, key)
        if fc["status"] == "accepted":
            scores = 0.5 * classic + 0.5 * fc["scores"]
            model_name = "Momentum + Mean reversion + Forecast"
        else:
            scores = classic
            model_name = "Momentum + Mean reversion"

        def r(v):
            return None if v is None else round(float(v), 4)

        return {
            "model": model_name,
            "scores": {t: round(float(s), 4) for t, s in zip(tickers, scores)},
            "forecast": {
                "status": fc["status"], "kind": fc.get("kind"), "reason": fc.get("reason"),
                "ic_forecast": r(fc.get("ic_forecast")), "ic_baseline": r(fc.get("ic_baseline")),
                "n_obs": fc.get("n_obs", 0), "min_ic": self.min_ic,
            },
            "_raw_scores": scores,  # numpy array, not sent to the client
        }

    # --------------------------------------------------------------- weights
    def build_weights(self, signals: Dict[str, Any], lr: np.ndarray) -> Tuple[np.ndarray, Dict[str, Any]]:
        """Target weights from the scores and the covariance of log returns (see models/optimizer.py)."""
        cov = np.atleast_2d(np.cov(lr.T))
        return build_weights(self.optimizer, signals["_raw_scores"], cov, self.max_weight,
                             self.shrinkage, self.tilt)

    def weights_from_window(self, lr_window: np.ndarray) -> np.ndarray:
        """Weights built from a training window only (used by the walk-forward backtest)."""
        cov = np.atleast_2d(np.cov(lr_window.T))
        w, _ = build_weights(self.optimizer, classic_scores(lr_window), cov, self.max_weight,
                             self.shrinkage, self.tilt)
        return w


if __name__ == "__main__":
    from python_backend.services.market_data import MarketDataService
    st = MarketDataService(["AAPL", "MSFT", "NVDA", "JPM", "GS"]).get_latest_market_state()
    agent = AlphaAgent(forecaster="ridge")
    sig = agent.generate_signals(st)
    print(sig["model"], sig["forecast"])
