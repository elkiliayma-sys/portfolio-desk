"""Risk stage: measures portfolio risk (C++ engine) and enforces the risk limits."""
import logging
import sys
import time
from pathlib import Path
from statistics import NormalDist
from typing import Any, Dict, List, Optional

import numpy as np

# The native `cpp_risk` module is built inside cpp_core (setup.py --inplace) or cpp_core/build.
_ROOT = Path(__file__).resolve().parent.parent.parent
for _p in [_ROOT / "cpp_core", *(_ROOT / "cpp_core" / "build").glob("lib*"),
           *(_ROOT / "cpp_core" / "build").glob("Release"), _ROOT / "cpp_core" / "build"]:
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.append(str(_p))

try:
    import cpp_risk
    HAS_CPP = hasattr(cpp_risk.RiskEngine, "bootstrap_risk")  # an old build without the bootstrap is ignored
except ImportError:
    cpp_risk = None
    HAS_CPP = False

logger = logging.getLogger("portfolio.risk")
logger.info("Risk engine: %s", "native C++20" if HAS_CPP else "Python fallback")

METRIC_KEYS = ("mean_return", "volatility", "skewness", "kurtosis", "historical_var", "historical_es",
               "cornish_fisher_var", "cornish_fisher_cvar", "max_drawdown")


def _py_risk_metrics(returns: np.ndarray, confidence: float) -> Dict[str, float]:
    """Exact Python replica of the C++ engine, used when the native module is not built."""
    n = len(returns)
    out = dict.fromkeys(METRIC_KEYS, 0.0)
    if n < 4:
        return out
    alpha = 1.0 - confidence

    # Moments
    mu = float(returns.mean())
    d = returns - mu
    m2, m3, m4 = (d ** 2).sum(), (d ** 3).sum(), (d ** 4).sum()
    var_pop = m2 / n
    vol = float(np.sqrt(m2 / (n - 1)))
    S = (m3 / n) / var_pop ** 1.5 if var_pop > 1e-18 else 0.0       # skewness
    K = (m4 / n) / var_pop ** 2 - 3.0 if var_pop > 1e-18 else 0.0   # excess kurtosis

    # Historical VaR / Expected Shortfall
    srt = np.sort(returns)
    tail = int(min(max(1, np.ceil(alpha * n)), n))
    h_var = max(0.0, -float(srt[tail - 1]))
    h_es = max(0.0, -float(srt[:tail].mean()))

    # Cornish-Fisher VaR and modified Expected Shortfall
    nd = NormalDist()
    z = nd.inv_cdf(alpha)
    z2, z3 = z * z, z ** 3
    z_cf = z + (z2 - 1) * S / 6 + (z3 - 3 * z) * K / 24 - (2 * z3 - 5 * z) * S * S / 36
    cf_var = max(0.0, -(mu + vol * z_cf))
    H3, H4 = z3 - 3 * z, z2 * z2 - 6 * z2 + 3
    H6 = z3 * z3 - 15 * z2 * z2 + 45 * z2 - 15
    bracket = 1 + (S / 6) * H3 + (K / 24) * H4 + (S * S / 72) * H6
    cf_es = -mu + vol * (nd.pdf(z) / alpha) * bracket
    cf_es = max(cf_es, cf_var, h_es, 0.0)  # safeguard against an unstable expansion

    # Maximum drawdown
    equity = np.cumprod(1.0 + returns)
    peak = np.maximum.accumulate(np.maximum(equity, 1.0))
    mdd = float(np.max((peak - equity) / peak))

    out.update(mean_return=mu, volatility=vol, skewness=float(S), kurtosis=float(K),
               historical_var=h_var, historical_es=h_es, cornish_fisher_var=cf_var,
               cornish_fisher_cvar=float(cf_es), max_drawdown=mdd)
    return out


def bootstrap_risk_py(returns: np.ndarray, confidence: float, horizon: int, n_sims: int,
                      block_length: int, seed: int) -> Dict[str, float]:
    """Numpy block bootstrap (same method as the C++ engine, different random generator)."""
    n = len(returns)
    if n < block_length:
        raise ValueError("not enough returns for the requested block length")
    rng = np.random.default_rng(seed)
    n_blocks = int(np.ceil(horizon / block_length))
    offsets = np.arange(block_length)
    chunks: List[np.ndarray] = []
    done = 0
    while done < n_sims:                                   # chunked to bound memory use
        m = min(100_000, n_sims - done)
        starts = rng.integers(0, n - block_length + 1, size=(m, n_blocks))
        paths = returns[(starts[:, :, None] + offsets).reshape(m, -1)[:, :horizon]]
        chunks.append(np.prod(1.0 + paths, axis=1) - 1.0)
        done += m
    ret = np.concatenate(chunks)
    losses = -ret
    tail = int(min(max(1, np.ceil((1.0 - confidence) * n_sims)), n_sims))
    srt = np.partition(losses, n_sims - tail)
    return {"var": max(0.0, float(srt[n_sims - tail])),
            "es": max(0.0, float(srt[n_sims - tail:].mean())),
            "mean_return": float(ret.mean()), "n_sims": n_sims, "horizon": horizon}


def ewma_scaled_returns(returns: np.ndarray, lam: float = 0.94) -> np.ndarray:
    """Filtered historical simulation input: past returns rescaled to TODAY's volatility.

    Each return is divided by the EWMA volatility estimated just before it, then multiplied by the
    current EWMA volatility forecast. A calm past is therefore scaled up when the market is turbulent now
    (and vice versa), which reacts faster to regime changes than a plain historical window.
    """
    n = len(returns)
    var = np.empty(n + 1)
    var[0] = max(float(np.var(returns[:20])) if n >= 20 else float(np.var(returns)), 1e-12)
    for t in range(n):                                    # var[t] is the forecast made BEFORE return t
        var[t + 1] = lam * var[t] + (1.0 - lam) * returns[t] ** 2
    sigma = np.sqrt(np.maximum(var, 1e-18))
    return returns / sigma[:n] * sigma[n]


class RiskAgent:
    """Measures risk and, if limits are breached, scales the exposure down."""

    def __init__(self, max_cvar: float = 0.05, max_drawdown: float = 0.15, confidence: float = 0.99,
                 ewma_lambda: float = 0.94, bootstrap_sims: int = 200_000, bootstrap_horizon: int = 10):
        self.max_cvar = max_cvar
        self.max_drawdown = max_drawdown
        self.confidence = confidence
        self.ewma_lambda = ewma_lambda
        self.bootstrap_sims = bootstrap_sims
        self.bootstrap_horizon = bootstrap_horizon

    @property
    def engine_name(self) -> str:
        return "C++20 Native" if HAS_CPP else "Python Fallback"

    def measure(self, portfolio_returns: np.ndarray, confidence: Optional[float] = None) -> Dict[str, float]:
        """Risk metrics of a return series (C++ engine if available, Python replica otherwise)."""
        conf = self.confidence if confidence is None else confidence
        if HAS_CPP:
            m = cpp_risk.RiskEngine.calculate_portfolio_risk(portfolio_returns.tolist(), conf)
            return {k: float(getattr(m, k)) for k in METRIC_KEYS}
        return _py_risk_metrics(portfolio_returns, conf)

    def measure_full(self, portfolio_returns: np.ndarray) -> Dict[str, float]:
        """Raw metrics plus the filtered-simulation tail; the binding CVaR / VaR are the more conservative."""
        m = self.measure(portfolio_returns)
        if len(portfolio_returns) >= 30:
            f = self.measure(ewma_scaled_returns(portfolio_returns, self.ewma_lambda))
            m["fhs_var"], m["fhs_cvar"] = f["historical_var"], f["historical_es"]
        else:
            m["fhs_var"], m["fhs_cvar"] = 0.0, 0.0
        m["binding_var"] = max(m["cornish_fisher_var"], m["fhs_var"])
        m["binding_cvar"] = max(m["cornish_fisher_cvar"], m["fhs_cvar"])
        return m

    def bootstrap(self, portfolio_returns: np.ndarray, seed: int = 42) -> Optional[Dict[str, Any]]:
        """Multi-day stress simulation (block bootstrap). Informational: it does not bind the limits."""
        if len(portfolio_returns) < 30 or self.bootstrap_sims <= 0:
            return None
        t0 = time.perf_counter()
        block = 5
        if HAS_CPP:
            b = cpp_risk.RiskEngine.bootstrap_risk(portfolio_returns.tolist(), self.confidence,
                                                   self.bootstrap_horizon, self.bootstrap_sims, block, seed)
            res = {"var": b.var, "es": b.es, "mean_return": b.mean_return,
                   "n_sims": b.n_sims, "horizon": b.horizon}
        else:
            res = bootstrap_risk_py(portfolio_returns, self.confidence, self.bootstrap_horizon,
                                    self.bootstrap_sims, block, seed)
        res["elapsed_ms"] = round((time.perf_counter() - t0) * 1000, 1)
        res["engine"] = self.engine_name
        return res

    def _approved(self, m: Dict[str, float]) -> bool:
        """True if both the binding CVaR and the drawdown are within their limits."""
        if HAS_CPP:
            return bool(cpp_risk.RiskEngine.validate_risk_limits(
                m["binding_cvar"], self.max_cvar, m["max_drawdown"], self.max_drawdown))
        return m["binding_cvar"] <= self.max_cvar and m["max_drawdown"] <= self.max_drawdown

    def evaluate(self, returns_matrix: np.ndarray, weights: np.ndarray, exposure: float,
                 with_bootstrap: bool = True) -> Dict[str, Any]:
        """Evaluate the portfolio (invested share = `exposure`, rest in cash) and de-risk if needed."""
        notes: List[str] = []
        scale = float(exposure)
        metrics = self.measure_full(returns_matrix @ (weights * scale))
        approved = self._approved(metrics)
        initial_approved = approved
        initial_cvar = metrics["binding_cvar"]

        # De-risking loop: risk is roughly proportional to exposure, so scale it down directly.
        attempts = 0
        while not approved and attempts < 6 and scale > 0.0:
            attempts += 1
            ratios = []
            if metrics["binding_cvar"] > 0:
                ratios.append(self.max_cvar / metrics["binding_cvar"])
            if metrics["max_drawdown"] > 0:
                ratios.append(self.max_drawdown / metrics["max_drawdown"])
            factor = min(min(ratios) * 0.95 if ratios else 0.5, 0.95)  # 5% safety margin
            scale *= factor
            metrics = self.measure_full(returns_matrix @ (weights * scale))
            approved = self._approved(metrics)
            notes.append(f"De-risking step {attempts}: exposure reduced to {scale:.1%}")

        if initial_approved:
            status = "APPROVED"
        elif approved:
            status = "ADJUSTED"
        else:
            status, scale = "REJECTED", 0.0
            notes.append("Limits still breached after de-risking: portfolio moved to 100% cash")

        final_returns = returns_matrix @ (weights * scale)
        return {
            "status": status,
            "approved": approved,
            "final_exposure": round(scale, 4),
            "initial_cvar": round(initial_cvar, 6),
            "metrics": metrics,
            "bootstrap": self.bootstrap(final_returns) if with_bootstrap and scale > 0 else None,
            "limits": {"max_cvar": self.max_cvar, "max_drawdown": self.max_drawdown,
                       "confidence": self.confidence},
            "engine": self.engine_name,
            "notes": notes,
        }


if __name__ == "__main__":
    rng = np.random.default_rng(0)
    R = rng.normal(0.0005, 0.012, (250, 4))
    print(RiskAgent().evaluate(R, np.full(4, 0.25), 1.0)["status"])
