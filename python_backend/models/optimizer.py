"""Portfolio construction that uses the covariance matrix.

Three methods are available:
  * ``risk_parity_tilt`` (default): every asset gets a RISK budget (its share of portfolio variance)
    tilted by its signal score, and the weights are solved so that risk contributions match the budgets.
  * ``min_variance``: long-only minimum-variance portfolio.
  * ``signal``: the original heuristic exp(score) / volatility (does not use correlations).
"""
from typing import Dict, Tuple

import numpy as np


def shrink_cov(cov: np.ndarray, delta: float) -> np.ndarray:
    """Shrink the sample covariance toward its diagonal: (1 - delta) * cov + delta * diag(cov).

    The sample covariance of ~20 assets estimated on a few hundred days is noisy; shrinking it keeps
    the optimizer from over-reacting to chance correlations.
    """
    cov = np.atleast_2d(cov)
    return (1.0 - delta) * cov + delta * np.diag(np.diag(cov))


def cap_weights(w: np.ndarray, cap: float) -> np.ndarray:
    """Cap every weight at `cap`, redistribute the excess to the others, return weights summing to 1."""
    n = len(w)
    cap = max(cap, 1.0 / n)  # a cap below 1/n would make the problem infeasible
    w = w / w.sum()
    for _ in range(n + 1):
        over = w > cap + 1e-12
        if not over.any():
            break
        excess = (w[over] - cap).sum()
        w[over] = cap
        free = ~over & (w < cap - 1e-12)
        if not free.any():
            break
        w[free] += excess * w[free] / w[free].sum()  # spread the excess proportionally
    return w / w.sum()


def risk_contributions(w: np.ndarray, cov: np.ndarray) -> np.ndarray:
    """Share of portfolio variance attributable to each asset: w_i (Sigma w)_i / (w' Sigma w)."""
    cov = np.atleast_2d(cov)
    pvar = float(w @ cov @ w)
    if pvar <= 1e-18:
        return np.zeros(len(w))
    return w * (cov @ w) / pvar


def risk_budget_weights(cov: np.ndarray, budgets: np.ndarray, iters: int = 2000, tol: float = 1e-12) -> np.ndarray:
    """Long-only weights whose risk contributions equal `budgets` (generalized equal-risk-contribution).

    Fixed-point iteration: at the solution w_i * (Sigma w)_i is proportional to b_i, hence
    w_i ∝ b_i / (Sigma w)_i. A damping factor of 0.5 makes the iteration converge reliably.
    """
    cov = np.atleast_2d(cov)
    n = cov.shape[0]
    budgets = np.asarray(budgets, dtype=float)
    budgets = budgets / budgets.sum()
    w = 1.0 / np.sqrt(np.maximum(np.diag(cov), 1e-18))  # start from inverse-volatility weights
    w /= w.sum()
    for _ in range(iters):
        marginal = np.maximum(cov @ w, 1e-18)           # marginal risk, kept positive for stability
        w_new = budgets / marginal
        w_new /= w_new.sum()
        w_next = 0.5 * w + 0.5 * w_new
        if np.abs(w_next - w).max() < tol:
            w = w_next
            break
        w = w_next
    return w / w.sum() if n else w


def _project_simplex(v: np.ndarray) -> np.ndarray:
    """Euclidean projection of `v` onto the probability simplex (Duchi et al., 2008)."""
    n = len(v)
    u = np.sort(v)[::-1]
    css = np.cumsum(u)
    rho = np.nonzero(u * np.arange(1, n + 1) > (css - 1.0))[0][-1]
    theta = (css[rho] - 1.0) / (rho + 1.0)
    return np.maximum(v - theta, 0.0)


def min_variance_weights(cov: np.ndarray, iters: int = 5000) -> np.ndarray:
    """Long-only minimum-variance weights by projected gradient descent on the simplex."""
    cov = np.atleast_2d(cov)
    n = cov.shape[0]
    w = np.full(n, 1.0 / n)
    lipschitz = 2.0 * max(float(np.linalg.eigvalsh(cov).max()), 1e-18)
    step = 1.0 / lipschitz
    for _ in range(iters):
        w_new = _project_simplex(w - step * 2.0 * (cov @ w))
        if np.abs(w_new - w).max() < 1e-12:
            w = w_new
            break
        w = w_new
    return w


def signal_weights(scores: np.ndarray, vols: np.ndarray) -> np.ndarray:
    """Original heuristic: exp(1.5 * score) / volatility, normalized."""
    raw = np.exp(1.5 * scores) / np.maximum(vols, 1e-6)
    return raw / raw.sum()


def build_weights(method: str, scores: np.ndarray, cov: np.ndarray, max_weight: float,
                  shrinkage: float = 0.2, tilt: float = 1.0) -> Tuple[np.ndarray, Dict[str, object]]:
    """Return (weights summing to 1, info dict) for the requested method."""
    cov = shrink_cov(cov, shrinkage)
    vols = np.sqrt(np.maximum(np.diag(cov), 1e-18))
    if method == "min_variance":
        w = min_variance_weights(cov)
    elif method == "signal":
        w = signal_weights(scores, vols)
    else:  # risk_parity_tilt
        method = "risk_parity_tilt"
        budgets = np.exp(tilt * scores)
        w = risk_budget_weights(cov, budgets)
    w = cap_weights(np.maximum(w, 1e-12), max_weight)
    return w, {"method": method, "risk_contribution": risk_contributions(w, cov).tolist()}
