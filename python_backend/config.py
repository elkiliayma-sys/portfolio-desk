"""Central configuration of the backend.

Every value can be overridden with an environment variable prefixed by ``PD_``
(for example ``PD_MAX_CVAR=0.04``).
"""
import os
from dataclasses import dataclass, field
from typing import List


def _env_float(name: str, default: float) -> float:
    """Read a float environment variable, falling back to `default` if missing or invalid."""
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    """Read an integer environment variable, falling back to `default` if missing or invalid."""
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    # ---- Universe -----------------------------------------------------------
    default_tickers: List[str] = field(default_factory=lambda: [
        t.strip().upper()
        for t in os.getenv("PD_TICKERS", "AAPL,MSFT,NVDA,JPM,GS").split(",")
        if t.strip()
    ])
    max_tickers: int = _env_int("PD_MAX_TICKERS", 20)
    # Two years of history: enough for a walk-forward backtest and a VaR back-test.
    history_period: str = os.getenv("PD_HISTORY_PERIOD", "2y")

    # ---- Risk limits (daily returns) ---------------------------------------
    confidence_level: float = _env_float("PD_CONFIDENCE", 0.99)
    max_cvar: float = _env_float("PD_MAX_CVAR", 0.05)
    max_drawdown: float = _env_float("PD_MAX_DRAWDOWN", 0.15)
    ewma_lambda: float = _env_float("PD_EWMA_LAMBDA", 0.94)      # volatility decay for filtered simulation
    bootstrap_sims: int = _env_int("PD_BOOTSTRAP_SIMS", 200_000)  # paths of the multi-day stress simulation
    bootstrap_horizon: int = _env_int("PD_BOOTSTRAP_HORIZON", 10)  # days

    # ---- Portfolio construction --------------------------------------------
    # "risk_parity_tilt" (default), "min_variance" or "signal" (old exp(score)/vol heuristic)
    optimizer: str = os.getenv("PD_OPTIMIZER", "risk_parity_tilt")
    max_weight: float = _env_float("PD_MAX_WEIGHT", 0.30)
    cov_shrinkage: float = _env_float("PD_COV_SHRINKAGE", 0.20)   # shrink the covariance toward its diagonal
    signal_tilt: float = _env_float("PD_SIGNAL_TILT", 1.0)         # strength of the signal tilt on risk budgets

    # ---- Forecast model (signal stage) -------------------------------------
    # "lstm" (falls back to "ridge" without PyTorch), "ridge" or "none"
    forecaster: str = os.getenv("PD_FORECASTER", "lstm")
    forecast_min_ic: float = _env_float("PD_FORECAST_MIN_IC", 0.01)  # minimum out-of-sample IC to be used

    # ---- Walk-forward backtest ---------------------------------------------
    backtest_lookback: int = _env_int("PD_BT_LOOKBACK", 126)    # training window (days)
    backtest_rebalance: int = _env_int("PD_BT_REBALANCE", 21)   # rebalance every N days

    # ---- Execution and costs ------------------------------------------------
    capital: float = _env_float("PD_CAPITAL", 100_000.0)
    min_trade_weight: float = _env_float("PD_MIN_TRADE_WEIGHT", 0.01)
    commission_bps: float = _env_float("PD_COMMISSION_BPS", 1.0)
    half_spread_bps: float = _env_float("PD_HALF_SPREAD_BPS", 2.0)
    default_adv_usd: float = _env_float("PD_ASSUMED_ADV_USD", 50_000_000.0)  # used only if volume is missing
    max_participation: float = _env_float("PD_MAX_PARTICIPATION", 0.10)      # warn above 10% of daily volume

    # ---- Refresh rates ------------------------------------------------------
    tick_seconds: float = _env_float("PD_TICK_SECONDS", 5.0)
    market_ttl_seconds: int = _env_int("PD_MARKET_TTL", 300)
    news_ttl_seconds: int = _env_int("PD_NEWS_TTL", 300)

    # ---- Persistence --------------------------------------------------------
    db_path: str = os.getenv("PD_DB_PATH", "data/portfolio.db")

    # ---- API protection -----------------------------------------------------
    api_token: str = os.getenv("PD_API_TOKEN", "")               # empty = authentication disabled
    max_sessions: int = _env_int("PD_MAX_SESSIONS", 32)          # distinct (assets, amount) pipelines kept in memory
    max_ws_per_ip: int = _env_int("PD_MAX_WS_PER_IP", 10)
    config_min_interval: float = _env_float("PD_CONFIG_MIN_INTERVAL", 1.0)  # seconds between two config changes
    rest_per_minute: int = _env_int("PD_REST_PER_MINUTE", 30)    # REST analysis requests per IP per minute


settings = Settings()
