import numpy as np

from python_backend.agents.risk_agent import (RiskAgent, _py_risk_metrics, bootstrap_risk_py,
                                              ewma_scaled_returns)


def test_normal_data_matches_closed_form():
    r = np.random.default_rng(1).normal(0.0005, 0.01, 200_000)
    m = _py_risk_metrics(r, 0.99)
    assert abs(m["cornish_fisher_var"] - (2.326348 * 0.01 - 0.0005)) < 5e-4
    assert abs(m["cornish_fisher_cvar"] - (2.665214 * 0.01 - 0.0005)) < 1e-3
    assert m["cornish_fisher_cvar"] >= m["cornish_fisher_var"]


def test_known_drawdown():
    m = _py_risk_metrics(np.array([0.10, -0.20, 0.05, 0.0]), 0.9)
    assert abs(m["max_drawdown"] - 0.20) < 1e-12


def test_too_few_points_returns_zeros():
    assert _py_risk_metrics(np.array([0.01, 0.02]), 0.99)["volatility"] == 0.0


def test_filtered_returns_react_to_current_volatility():
    rng = np.random.default_rng(0)
    calm_then_wild = np.concatenate([rng.normal(0, 0.005, 400), rng.normal(0, 0.03, 40)])
    scaled = ewma_scaled_returns(calm_then_wild)
    # the calm past is scaled UP so the history reflects today's turbulence
    assert scaled[:400].std() > 3 * calm_then_wild[:400].std()


def test_binding_cvar_is_the_most_conservative():
    r = np.random.default_rng(3).standard_t(4, 500) * 0.01
    m = RiskAgent().measure_full(r)
    assert m["binding_cvar"] == max(m["cornish_fisher_cvar"], m["fhs_cvar"])
    assert m["binding_var"] >= m["cornish_fisher_var"]


def test_derisking_brings_a_risky_portfolio_within_limits():
    R = np.random.default_rng(1).normal(0, 0.03, (250, 4))
    R[10] = -0.2
    agent = RiskAgent()
    ev = agent.evaluate(R, np.full(4, 0.25), 1.0, with_bootstrap=False)
    assert ev["status"] in ("ADJUSTED", "REJECTED")
    if ev["status"] == "ADJUSTED":
        assert ev["metrics"]["binding_cvar"] <= agent.max_cvar and ev["metrics"]["max_drawdown"] <= agent.max_drawdown
        assert ev["final_exposure"] < 1.0


def test_calm_portfolio_is_approved_untouched():
    R = np.random.default_rng(2).normal(0.0005, 0.004, (250, 3))
    ev = RiskAgent().evaluate(R, np.full(3, 1 / 3), 0.85, with_bootstrap=False)
    assert ev["status"] == "APPROVED" and ev["final_exposure"] == 0.85


def test_bootstrap_follows_sqrt_time_scaling_and_is_deterministic():
    r = np.random.default_rng(7).normal(0, 0.01, 2000)
    a = bootstrap_risk_py(r, 0.99, 10, 50_000, 1, 123)
    b = bootstrap_risk_py(r, 0.99, 10, 50_000, 1, 123)
    assert a == b and a["es"] >= a["var"]
    expected = 2.326 * 0.01 * np.sqrt(10)
    assert abs(a["var"] - expected) / expected < 0.1
