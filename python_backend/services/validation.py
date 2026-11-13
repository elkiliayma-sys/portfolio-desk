"""Model validation: out-of-sample Information Coefficient and VaR back-test (Kupiec test)."""
import math
from typing import Any, Callable, Dict, Optional

import numpy as np
import pandas as pd


def spearman(a: np.ndarray, b: np.ndarray) -> Optional[float]:
    """Spearman rank correlation (ties get average ranks). None if one side is constant."""
    ra = pd.Series(a).rank().to_numpy()
    rb = pd.Series(b).rank().to_numpy()
    if ra.std() < 1e-12 or rb.std() < 1e-12:
        return None
    return float(np.corrcoef(ra, rb)[0, 1])


def validate_forecaster(make_fn: Callable[[], Any], baseline_fn: Callable[[np.ndarray], np.ndarray],
                        lr: np.ndarray, seq_len: int = 20, n_folds: int = 5, min_train: int = 150) -> Dict[str, Any]:
    """Expanding-window walk-forward test of a forecaster against a baseline signal.

    For each fold the model is trained on the past only, then predicts every day of the fold.
    The Information Coefficient (IC) is the cross-sectional Spearman correlation between the
    prediction made BEFORE a day and the return realized on that day, averaged over all days.
    `baseline_fn(history)` returns the baseline score vector from the returns observed before a day.
    """
    T, N = lr.shape
    result: Dict[str, Any] = {"ic_forecast": None, "ic_baseline": None, "n_obs": 0, "folds": 0}
    if N < 3:
        result["reason"] = "at least 3 assets are required to measure a cross-sectional IC"
        return result
    if T < min_train + n_folds * 10 or T < seq_len + 60:
        result["reason"] = f"not enough history ({T} days)"
        return result

    edges = np.linspace(min_train, T, n_folds + 1).astype(int)
    ic_f, ic_b = [], []
    for k in range(n_folds):
        a, b = edges[k], edges[k + 1]
        train = lr[:a]
        mu, sd = train.mean(0), train.std(0) + 1e-9           # statistics from the training data ONLY
        z = (lr - mu) / sd
        model = make_fn()
        if model is None:
            result["reason"] = "forecasting disabled"
            return result
        model.fit(z[:a])
        for t in range(a, b):
            pred = model.predict(z[t - seq_len:t])
            base = baseline_fn(lr[max(0, t - 60):t])
            realized = lr[t]
            f, g = spearman(pred, realized), spearman(base, realized)
            if f is not None and g is not None:
                ic_f.append(f)
                ic_b.append(g)

    if not ic_f:
        result["reason"] = "no valid observation"
        return result
    result.update({
        "ic_forecast": float(np.mean(ic_f)),
        "ic_baseline": float(np.mean(ic_b)),
        "n_obs": len(ic_f),
        "folds": n_folds,
    })
    return result


def kupiec_pof(exceedances: int, n: int, p: float) -> Dict[str, float]:
    """Kupiec proportion-of-failures likelihood-ratio test.

    H0: the VaR exceedance probability equals p. LR ~ chi-square(1); the p-value is erfc(sqrt(LR / 2)).
    """
    x = exceedances
    phat = x / n

    def ll(count: float, prob: float) -> float:
        """count * ln(prob), with the convention 0 * ln(anything) = 0."""
        return count * math.log(prob) if count > 0 else 0.0

    log_l0 = ll(n - x, 1 - p) + ll(x, p)            # likelihood under H0
    log_l1 = ll(n - x, 1 - phat) + ll(x, phat)      # likelihood at the observed rate
    lr = max(-2.0 * (log_l0 - log_l1), 0.0)
    return {"lr": lr, "p_value": float(math.erfc(math.sqrt(lr / 2.0)))}


def var_backtest(returns: np.ndarray, var_fn: Callable[[np.ndarray, float], float],
                 confidence: float, window: int = 250, min_forecasts: int = 100) -> Dict[str, Any]:
    """Rolling one-day-ahead VaR back-test.

    For each day t, VaR is estimated from the previous `window` returns; an exceedance occurs when the
    realized loss on day t is larger than that VaR. The Kupiec test compares the exceedance rate to 1 - confidence.
    """
    T = len(returns)
    n = T - window
    out: Dict[str, Any] = {"confidence": confidence, "n": max(n, 0)}
    if n < min_forecasts:
        out["available"] = False
        out["reason"] = f"needs at least {window + min_forecasts} days of history"
        return out
    exceed = 0
    for t in range(window, T):
        var_t = var_fn(returns[t - window:t], confidence)
        if returns[t] < -var_t:
            exceed += 1
    p = 1.0 - confidence
    test = kupiec_pof(exceed, n, p)
    out.update({
        "available": True,
        "expected": round(p * n, 2),
        "exceedances": exceed,
        "rate": exceed / n,
        "lr": test["lr"],
        "p_value": test["p_value"],
        "passed": test["p_value"] > 0.05,
    })
    return out
