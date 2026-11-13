"""Order slicing policy (Almgren-Chriss style trade-off between impact and timing risk)."""
from typing import Dict, List

import numpy as np


class ExecutionPolicy:
    """Chooses how many slices an order is split into.

    NOTE: this is an analytical policy, not a trained one. For each candidate number of
    slices we compute an expected cost (market impact + timing risk) and keep the cheapest.

    Candidate actions: 1 slice, 4 slices or 8 slices.
    """

    ACTIONS = (1, 4, 8)

    def __init__(self, risk_aversion: float = 0.5):
        self.risk_aversion = risk_aversion

    def q_values(self, market_impact_bps: float, volatility_bps: float) -> np.ndarray:
        """Score of each action = -(expected cost in bps). Higher is better."""
        q = []
        for n in self.ACTIONS:
            impact = market_impact_bps / np.sqrt(n)                                  # smaller child orders -> less impact
            timing = self.risk_aversion * volatility_bps * np.sqrt(n / 8.0) * 0.25   # longer horizon -> more price risk
            q.append(-(impact + timing))
        return np.array(q)

    def plan_execution(self, order_size: float, market_impact_bps: float,
                       volatility_bps: float) -> Dict[str, object]:
        """Split `order_size` (notional, > 0) into equal slices."""
        if order_size <= 0:
            return {"slices": 0, "schedule": [], "impact_bps": 0.0, "expected_cost_bps": 0.0}
        q = self.q_values(market_impact_bps, volatility_bps)
        action = int(np.argmax(q))
        n = self.ACTIONS[action]
        schedule: List[float] = [round(order_size / n, 2)] * n
        return {
            "slices": n,
            "schedule": schedule,
            "impact_bps": round(float(market_impact_bps / np.sqrt(n)), 2),  # market impact after slicing
            "expected_cost_bps": round(float(-q[action]), 2),                # impact + timing risk
        }
