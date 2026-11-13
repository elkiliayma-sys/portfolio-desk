import numpy as np

from python_backend.agents.alpha_agent import classic_scores
from python_backend.models.forecasters import RidgeForecaster
from python_backend.services.validation import kupiec_pof, spearman, validate_forecaster, var_backtest


def test_spearman_known_values():
    assert abs(spearman(np.array([1, 2, 3, 4.0]), np.array([10, 20, 30, 40.0])) - 1) < 1e-12
    assert abs(spearman(np.array([1, 2, 3, 4.0]), np.array([4, 3, 2, 1.0])) + 1) < 1e-12
    assert spearman(np.array([1, 1, 1.0]), np.array([1, 2, 3.0])) is None


def test_kupiec_values():
    # reference values from the chi-square(1) distribution
    k = kupiec_pof(2, 250, 0.01)
    assert abs(k["p_value"] - 0.7419) < 1e-3
    assert kupiec_pof(8, 250, 0.01)["p_value"] < 0.01          # far too many exceedances
    assert kupiec_pof(0, 250, 0.01)["p_value"] < 0.05          # suspiciously few exceedances
    assert abs(kupiec_pof(15, 250, 0.05)["p_value"] - 0.4812) < 1e-3


def test_var_backtest_on_well_specified_model_passes():
    r = np.random.default_rng(11).normal(0, 0.01, 800)
    res = var_backtest(r, lambda w, c: 2.326 * w.std(), 0.99)
    assert res["available"] and res["n"] == 550 and res["p_value"] > 0.01


def test_var_backtest_detects_a_model_that_underestimates_risk():
    r = np.random.default_rng(12).standard_t(3, 800) * 0.01
    res = var_backtest(r, lambda w, c: 0.5 * w.std(), 0.99)     # absurdly small VaR
    assert res["exceedances"] > 3 * res["expected"] and not res["passed"]


def test_var_backtest_needs_enough_history():
    assert var_backtest(np.zeros(200), lambda w, c: 0.01, 0.99)["available"] is False


def _returns(ar: float, T=700, N=6, seed=0):
    """Returns whose next-day value depends on today's (AR(1) with coefficient `ar`)."""
    rng = np.random.default_rng(seed)
    x = np.zeros((T, N))
    for t in range(1, T):
        x[t] = ar * x[t - 1] + rng.normal(0, 0.01, N)
    return x


def test_forecaster_finds_real_predictability():
    res = validate_forecaster(lambda: RidgeForecaster(10), classic_scores, _returns(0.35), seq_len=10)
    assert res["ic_forecast"] is not None and res["ic_forecast"] > 0.1 and res["n_obs"] > 300


def test_forecaster_finds_nothing_in_noise():
    res = validate_forecaster(lambda: RidgeForecaster(10), classic_scores, _returns(0.0, seed=5), seq_len=10)
    assert abs(res["ic_forecast"]) < 0.06


def test_validation_refuses_too_few_assets_or_history():
    assert validate_forecaster(lambda: RidgeForecaster(), classic_scores, _returns(0.3, N=2))["ic_forecast"] is None
    assert validate_forecaster(lambda: RidgeForecaster(), classic_scores, _returns(0.3, T=120))["ic_forecast"] is None
