"""Execution stage: converts target weights into concrete orders with realistic costs."""
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from python_backend.models.execution_policy import ExecutionPolicy


class ExecutionAgent:
    """Builds orders from the difference between target and current positions.

    Every fill pays: half the bid-ask spread, a market impact that grows with the square root of the
    participation in the average daily volume (reduced by slicing), and a commission. Sells are processed
    before buys, and a buy is shrunk to what the available cash can pay for.
    """

    def __init__(self, min_trade_weight: float = 0.01, commission_bps: float = 1.0,
                 half_spread_bps: float = 2.0, default_adv_usd: float = 50_000_000.0,
                 max_participation: float = 0.10):
        self.min_trade_weight = min_trade_weight    # ignore weight changes smaller than this
        self.commission_bps = commission_bps
        self.half_spread_bps = half_spread_bps
        self.default_adv_usd = default_adv_usd      # used only when the real volume is unknown
        self.max_participation = max_participation  # warn when an order exceeds this share of daily volume
        self.policy = ExecutionPolicy()

    @staticmethod
    def nav(cash: float, positions: Dict[str, float], prices: Dict[str, float]) -> float:
        """Net asset value: cash + market value of the positions."""
        return cash + sum(sh * prices.get(t, 0.0) for t, sh in positions.items())

    def build_orders(self, target: Dict[str, float], positions: Dict[str, float], cash: float,
                     prices: Dict[str, float], daily_vol: Dict[str, float], adv_usd: Dict[str, float],
                     allow_trading: bool = True, blocked_reason: str = "") -> Dict[str, Any]:
        """Return the orders needed to move from the current `positions` to the `target` weights."""
        nav = self.nav(cash, positions, prices)
        result: Dict[str, Any] = {"orders": [], "turnover": 0.0, "estimated_cost_usd": 0.0, "nav": round(nav, 2),
                                  "blocked": not allow_trading, "blocked_reason": blocked_reason,
                                  "warnings": []}
        if not allow_trading or nav <= 0:
            return result

        # 1. Desired trade (in whole shares) for each asset
        wanted: List[Tuple[str, int]] = []
        for t in sorted(set(target) | set(positions)):
            price = prices.get(t)
            if not price or price <= 0:
                continue
            cur_sh = int(positions.get(t, 0))
            tgt_sh = int((target.get(t, 0.0) * nav) // price)
            delta_w = abs(tgt_sh - cur_sh) * price / nav
            if tgt_sh != cur_sh and delta_w >= self.min_trade_weight:   # skip tiny differences
                wanted.append((t, tgt_sh - cur_sh))

        # 2. Process sells first (they free cash), then buys by decreasing size
        wanted.sort(key=lambda x: (x[1] > 0, -abs(x[1]) * prices[x[0]]))
        cash_run = cash
        orders: List[Dict[str, Any]] = []
        for t, dsh in wanted:
            price = prices[t]
            side = "BUY" if dsh > 0 else "SELL"
            shares = abs(dsh)
            vol_bps = daily_vol.get(t, 0.015) * 1e4
            adv = adv_usd.get(t)
            adv = adv if adv and np.isfinite(adv) and adv > 0 else self.default_adv_usd

            def cost_model(n_shares: int) -> Dict[str, Any]:
                notional = n_shares * price
                participation = notional / adv
                impact_bps = vol_bps * float(np.sqrt(participation)) * 0.5   # square-root impact model
                plan = self.policy.plan_execution(notional, impact_bps, vol_bps)
                slip_bps = self.half_spread_bps + plan["impact_bps"]
                fill = price * (1 + slip_bps / 1e4) if side == "BUY" else price * (1 - slip_bps / 1e4)
                commission = notional * self.commission_bps / 1e4
                return {"notional": notional, "participation": participation, "plan": plan,
                        "slip_bps": slip_bps, "fill": fill, "commission": commission}

            c = cost_model(shares)
            if side == "BUY":                                   # shrink the order to what cash can pay for
                while shares > 0 and shares * c["fill"] + c["commission"] > cash_run + 1e-9:
                    shares -= max(1, int(shares * 0.02))
                    c = cost_model(shares) if shares > 0 else c
                if shares <= 0:
                    result["warnings"].append(f"{t}: not enough cash to buy")
                    continue
            if c["participation"] > self.max_participation:
                result["warnings"].append(
                    f"{t}: order is {c['participation']:.1%} of average daily volume (above {self.max_participation:.0%})")

            slippage_usd = abs(c["fill"] - price) * shares
            fees = slippage_usd + c["commission"]
            proceeds = shares * c["fill"]
            cash_run += (-proceeds if side == "BUY" else proceeds) - c["commission"]
            orders.append({
                "ticker": t, "side": side, "shares": shares,
                "weight_delta": round((shares * price / nav) * (1 if side == "BUY" else -1), 4),
                "notional": round(shares * price, 2),
                "price": round(price, 4), "fill_price": round(c["fill"], 4),
                "slices": c["plan"]["slices"], "participation": round(c["participation"], 5),
                "slippage_bps": round(c["slip_bps"], 2), "commission_usd": round(c["commission"], 2),
                "fees_usd": round(fees, 2),
                "expected_cost_bps": round(fees / (shares * price) * 1e4, 2) if shares else 0.0,
            })

        result["orders"] = orders
        result["turnover"] = round(sum(o["notional"] for o in orders) / nav, 4)
        result["estimated_cost_usd"] = round(sum(o["fees_usd"] for o in orders), 2)
        return result

    @staticmethod
    def apply_fills(orders: List[Dict[str, Any]], positions: Dict[str, float], cash: float
                    ) -> Tuple[Dict[str, float], float]:
        """Update share counts and cash after the orders were filled (commission paid in cash)."""
        pos = dict(positions)
        for o in orders:
            value = o["shares"] * o["fill_price"]
            if o["side"] == "BUY":
                pos[o["ticker"]] = pos.get(o["ticker"], 0) + o["shares"]
                cash -= value + o["commission_usd"]
            else:
                pos[o["ticker"]] = pos.get(o["ticker"], 0) - o["shares"]
                cash += value - o["commission_usd"]
        return {t: int(s) for t, s in pos.items() if int(s) != 0}, cash


if __name__ == "__main__":
    ea = ExecutionAgent()
    out = ea.build_orders({"AAPL": 0.5, "MSFT": 0.5}, {}, 100_000.0, {"AAPL": 200.0, "MSFT": 400.0},
                          {"AAPL": 0.015, "MSFT": 0.012}, {"AAPL": 5e9, "MSFT": 4e9})
    print(out["orders"][0], ea.apply_fills(out["orders"], {}, 100_000.0))
