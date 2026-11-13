import numpy as np

from python_backend.services.backtest import walk_forward


def _data(T=400, N=3, seed=0):
    R = np.random.default_rng(seed).normal(0.0004, 0.01, (T, N))
    dates = [f"2024-{1 + i // 31:02d}-{1 + i % 28:02d}" for i in range(T)]
    return np.log1p(R), R, dates


def test_no_lookahead_each_window_ends_right_before_the_rebalance():
    lr, R, dates = _data()
    seen = []

    def weight_fn(lr_w, R_w):
        # the window must be exactly the `lookback` rows that precede the rebalance date
        start = next(i for i in range(len(lr)) if np.array_equal(lr[i:i + len(lr_w)], lr_w))
        seen.append(start + len(lr_w))
        return np.full(3, 1 / 3)

    res = walk_forward(lr, R, dates, weight_fn, lookback=100, rebalance=20, cost_bps=0)
    assert seen == list(range(100, 400, 20)) and res["n_rebalances"] == len(seen)


def test_costs_reduce_the_result_and_equal_weights_match_the_benchmark():
    lr, R, dates = _data(seed=1)
    free = walk_forward(lr, R, dates, lambda a, b: np.full(3, 1 / 3), 100, 20, 0.0)
    costly = walk_forward(lr, R, dates, lambda a, b: np.full(3, 1 / 3), 100, 20, 50.0)
    assert abs(free["metrics"]["total_return"] - free["benchmark_metrics"]["total_return"]) < 1e-12
    assert costly["metrics"]["total_return"] < free["metrics"]["total_return"]
    assert costly["metrics"]["total_costs"] > 0


def test_all_cash_strategy_is_flat():
    lr, R, dates = _data(seed=2)
    res = walk_forward(lr, R, dates, lambda a, b: np.zeros(3), 100, 20, 0.0)
    assert abs(res["metrics"]["total_return"]) < 1e-12 and abs(res["strategy"][-1] - 100) < 1e-9


def test_returns_none_when_history_is_too_short():
    lr, R, dates = _data(T=110)
    assert walk_forward(lr, R, dates, lambda a, b: np.full(3, 1 / 3), 100, 20) is None


def test_dates_are_aligned_with_the_out_of_sample_period():
    lr, R, dates = _data()
    res = walk_forward(lr, R, dates, lambda a, b: np.full(3, 1 / 3), 100, 20, 0.0)
    assert len(res["dates"]) == len(res["strategy"]) == len(res["benchmark"]) == 300
