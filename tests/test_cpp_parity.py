"""The native C++ engine must agree with the Python replica (skipped if the module is not built)."""
import numpy as np
import pytest

from python_backend.agents.risk_agent import METRIC_KEYS, _py_risk_metrics, bootstrap_risk_py

cpp = pytest.importorskip("cpp_risk")


def test_metrics_match_python_replica():
    r = np.random.default_rng(3).standard_t(4, 400) * 0.012 + 0.0004
    c = cpp.RiskEngine.calculate_portfolio_risk(r.tolist(), 0.99)
    p = _py_risk_metrics(r, 0.99)
    for k in METRIC_KEYS:
        assert abs(getattr(c, k) - p[k]) < 1e-8, k


def test_bootstrap_agrees_statistically_with_numpy():
    r = np.random.default_rng(4).normal(0.0003, 0.011, 800)
    c = cpp.RiskEngine.bootstrap_risk(r.tolist(), 0.99, 10, 200_000, 5, 42)
    p = bootstrap_risk_py(r, 0.99, 10, 200_000, 5, 42)
    assert abs(c.var - p["var"]) / p["var"] < 0.05 and abs(c.es - p["es"]) / p["es"] < 0.05
