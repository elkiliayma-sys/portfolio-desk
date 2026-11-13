"""Walk-forward (out-of-sample) backtest.

At every rebalance date the weights are built ONLY from the previous `lookback` days, then held
(and left to drift) until the next rebalance. Transaction costs are charged on the turnover.
An equal-weight portfolio rebalanced on the same schedule is the benchmark.
"""
from typing import Any, Callable, Dict, List, Optional

import numpy as np


def _metrics(daily: np.ndarray, turnover: List[float], costs: float) -> Dict[str, float]:
    """Performance statistics of a daily simple-return series."""
    equity = np.cumprod(1.0 + daily)
    peak = np.maximum.accumulate(np.maximum(equity, 1.0))
    n = len(daily)
    vol = float(daily.std(ddof=1) * np.sqrt(252)) if n > 1 else 0.0
    ann = float(equity[-1] ** (252.0 / n) - 1.0) if n > 0 and equity[-1] > 0 else 0.0
    return {
        "total_return": float(equity[-1] - 1.0),
        "ann_return": ann,
        "ann_volatility": vol,
        "sharpe": float(daily.mean() * 252 / vol) if vol > 1e-12 else 0.0,
        "max_drawdown": float(np.max((peak - equity) / peak)),
        "avg_turnover": float(np.mean(turnover)) if turnover else 0.0,
        "total_costs": float(costs),
    }


def _simulate(R: np.ndarray, weight_at: Callable[[int], np.ndarray], start: int, rebalance: int,
              cost_bps: float):
    """Run one strategy: weights chosen at each rebalance date, drifting in between."""
    T, N = R.shape
    equity = 1.0
    holdings = np.zeros(N)         # value held in each asset
    cash = 1.0
    daily: List[float] = []
    turnover: List[float] = []
    total_costs = 0.0
    t = start
    while t < T:
        w = weight_at(t)
        equity_before_costs = equity                      # the first day of the block bears the trading costs
        drifted = holdings / equity if equity > 0 else np.zeros(N)
        turn = float(np.abs(w - drifted).sum())
        cost = turn * cost_bps / 1e4 * equity
        equity -= cost
        total_costs += cost
        turnover.append(turn)
        holdings = w * equity
        cash = equity - holdings.sum()
        for d in range(t, min(t + rebalance, T)):
            before = equity_before_costs if d == t else equity
            holdings = holdings * (1.0 + R[d])
            equity = float(holdings.sum() + cash)
            daily.append(equity / before - 1.0)
        t += rebalance
    return np.array(daily), turnover, total_costs


def walk_forward(lr: np.ndarray, R: np.ndarray, dates: List[str],
                 weight_fn: Callable[[np.ndarray, np.ndarray], np.ndarray],
                 lookback: int = 126, rebalance: int = 21, cost_bps: float = 5.0) -> Optional[Dict[str, Any]]:
    """Run the walk-forward backtest. Returns None when the history is too short.

    lr, R   : (T, N) log returns and simple returns (same rows)
    dates   : T date strings aligned with the rows
    weight_fn(lr_window, R_window) -> weights (>= 0, sum <= 1; the rest is cash)
    """
    T, N = R.shape
    if T < lookback + rebalance + 10:
        return None

    cache: Dict[int, np.ndarray] = {}

    def strategy(t: int) -> np.ndarray:
        if t not in cache:
            cache[t] = np.asarray(weight_fn(lr[t - lookback:t], R[t - lookback:t]), dtype=float)
        return cache[t]

    equal = np.full(N, 1.0 / N)
    s_daily, s_turn, s_cost = _simulate(R, strategy, lookback, rebalance, cost_bps)
    b_daily, b_turn, b_cost = _simulate(R, lambda t: equal, lookback, rebalance, cost_bps)

    return {
        "dates": dates[lookback:],
        "strategy": (np.cumprod(1.0 + s_daily) * 100).tolist(),
        "benchmark": (np.cumprod(1.0 + b_daily) * 100).tolist(),
        "metrics": _metrics(s_daily, s_turn, s_cost),
        "benchmark_metrics": _metrics(b_daily, b_turn, b_cost),
        "lookback": lookback,
        "rebalance": rebalance,
        "cost_bps": cost_bps,
        "n_rebalances": len(s_turn),
    }
