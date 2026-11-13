import numpy as np

from python_backend.models.optimizer import (build_weights, cap_weights, min_variance_weights,
                                             risk_budget_weights, risk_contributions, shrink_cov)

COV = np.array([[0.04, 0.01, 0.0], [0.01, 0.09, 0.02], [0.0, 0.02, 0.16]])


def test_equal_risk_contribution():
    w = risk_budget_weights(COV, np.ones(3))
    assert abs(w.sum() - 1) < 1e-9
    assert np.allclose(risk_contributions(w, COV), 1 / 3, atol=1e-6)


def test_signal_tilted_budgets_are_respected():
    w = risk_budget_weights(COV, np.array([2.0, 1.0, 1.0]))
    assert np.allclose(risk_contributions(w, COV), [0.5, 0.25, 0.25], atol=1e-6)


def test_min_variance_matches_closed_form():
    cov = np.array([[0.04, 0.012], [0.012, 0.09]])
    w = min_variance_weights(cov)
    expected = (0.09 - 0.012) / (0.04 + 0.09 - 2 * 0.012)
    assert abs(w[0] - expected) < 1e-6 and abs(w.sum() - 1) < 1e-9


def test_cap_weights_redistributes_and_sums_to_one():
    w = cap_weights(np.array([10.0, 1, 1, 1, 1]), 0.3)
    assert abs(w.sum() - 1) < 1e-12 and w.max() <= 0.3 + 1e-9
    assert np.allclose(cap_weights(np.array([1.0, 2.0]), 0.3), [0.5, 0.5])  # infeasible cap -> 1/n


def test_shrinkage_keeps_the_diagonal_and_reduces_correlation():
    s = shrink_cov(COV, 0.5)
    assert np.allclose(np.diag(s), np.diag(COV)) and abs(s[0, 1]) < abs(COV[0, 1])


def test_build_weights_all_methods_are_valid_long_only():
    scores = np.array([0.5, 0.0, -0.5])
    for method in ("risk_parity_tilt", "min_variance", "signal"):
        w, info = build_weights(method, scores, COV, 0.6)
        assert abs(w.sum() - 1) < 1e-9 and (w >= 0).all() and w.max() <= 0.6 + 1e-9
        assert info["method"] == method


def test_better_signal_gets_more_weight_with_equal_risk_assets():
    cov = np.eye(3) * 0.04
    w, _ = build_weights("risk_parity_tilt", np.array([1.0, 0.0, -1.0]), cov, 1.0)
    assert w[0] > w[1] > w[2]


def test_single_asset():
    w, _ = build_weights("risk_parity_tilt", np.array([0.3]), np.array([[0.04]]), 0.3)
    assert np.allclose(w, [1.0])
