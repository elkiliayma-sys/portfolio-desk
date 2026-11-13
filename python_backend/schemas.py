"""Typed response models of the API (Pydantic v2).

They give the OpenAPI documentation (/docs) and validate what the REST endpoints return.
`extra="allow"` keeps the models tolerant: a new field added to the pipeline result never breaks the API,
while a test (tests/test_schema_sync.py) checks that the TypeScript types stay in sync with these models.
"""
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict


class _Model(BaseModel):
    model_config = ConfigDict(extra="allow")


class Metrics(_Model):
    cvar: float
    var: float
    volatility: float
    sharpe: float
    maxDrawdown: float
    skewness: float
    kurtosis: float
    exposure: float


class AllocationRow(_Model):
    ticker: str
    weight: float
    amount: float
    shares: int
    price: float
    score: float


class Order(_Model):
    ticker: str
    side: str
    shares: int
    notional: float
    price: float
    fill_price: float
    slices: int
    fees_usd: float
    expected_cost_bps: float
    time: Optional[str] = None


class ExecutionInfo(_Model):
    orders: List[Order]
    blotter: List[Order]
    turnover: float
    estimated_cost_usd: float
    nav: float
    blocked: bool
    blocked_reason: str
    warnings: List[str]


class MacroInfo(_Model):
    macro_sentiment_score: float
    market_regime: str
    exposure_multiplier: float
    n_headlines: int
    headlines: List[Dict[str, Any]]
    components: Dict[str, Optional[float]]


class ForecastInfo(_Model):
    status: str
    kind: Optional[str] = None
    reason: Optional[str] = None
    ic_forecast: Optional[float] = None
    ic_baseline: Optional[float] = None
    n_obs: int = 0
    min_ic: float = 0.0


class AlphaInfo(_Model):
    model: str
    optimizer: str
    scores: Dict[str, float]
    forecast: ForecastInfo
    raw_weights: Dict[str, float]


class BacktestInfo(_Model):
    dates: List[str]
    strategy: List[float]
    benchmark: List[float]
    metrics: Dict[str, float]
    benchmark_metrics: Dict[str, float]
    lookback: int
    rebalance: int
    cost_bps: float
    n_rebalances: int


class PipelineResult(_Model):
    """Full result of one pipeline cycle (what the WebSocket pushes as type='result')."""
    type: str = "result"
    cycle: int
    data_version: str
    capital: float
    nav: float
    pnl: float
    pnl_pct: float
    cash_balance: float
    allocation_base: float
    allocation: List[AllocationRow]
    invested_amount: float
    cash_amount: float
    tickers: List[str]
    tickers_count: int
    proposed_weights: Dict[str, float]
    macro_regime: str
    portfolio_cvar: float
    risk_veto_approved: bool
    engine_used: str
    status: str
    data_source: str
    as_of: str
    trading_enabled: bool
    timestamp: str
    latency_ms: int
    metrics: Metrics
    macro: MacroInfo
    alpha: AlphaInfo
    risk: Dict[str, Any]
    validation: Dict[str, Any]
    backtest: Optional[BacktestInfo] = None
    execution: ExecutionInfo
    charts: Dict[str, Any]
    history: List[Dict[str, Any]]
    agents: List[Dict[str, Any]]
    logs: List[Dict[str, Any]]


class Heartbeat(_Model):
    """Light message sent when nothing changed since the last full result."""
    type: str = "heartbeat"
    timestamp: str
    cycle: int
    data_version: Optional[str] = None
    next_refresh_s: float
    request_id: Optional[str] = None
