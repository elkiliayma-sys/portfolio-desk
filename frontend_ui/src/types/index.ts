export type AgentType = 'alpha' | 'risk' | 'execution' | 'macro';
export type AgentStatus = 'idle' | 'running' | 'warning' | 'error';
export type LogLevel = 'INFO' | 'WARNING' | 'CRITICAL';
export type MarketRegime = 'RISK_ON' | 'NEUTRAL' | 'RISK_OFF';
export type PipelineStatus = 'APPROVED' | 'ADJUSTED' | 'REJECTED_BY_RISK_MANAGER';

// NOTE: the fields of the interfaces below must stay in sync with python_backend/schemas.py.
// tests/test_schema_sync.py fails if a Pydantic field is missing here.

export interface RiskMetrics {
  cvar: number;        // binding CVaR at 99% (the more conservative of Cornish-Fisher and filtered simulation)
  var: number;         // binding VaR at 99%
  volatility: number;  // annualized
  sharpe: number;      // annualized
  maxDrawdown: number;
  skewness: number;
  kurtosis: number;
  exposure: number;    // invested share of capital (the rest is cash)
  cvar_cornish_fisher?: number;
  cvar_filtered?: number;
}

export interface AgentNode {
  id: string;
  name: string;
  type: AgentType;
  status: AgentStatus;
  lastOutput?: string;
}

export interface LogEntry {
  id: string;
  timestamp: string;
  level: LogLevel;
  message: string;
  agentId?: string;
}

export interface Headline {
  title: string;
  link: string;
  score: number;
}

export interface MacroInfo {
  macro_sentiment_score: number;
  market_regime: MarketRegime;
  exposure_multiplier: number;
  n_headlines: number;
  headlines: Headline[];
  components: Record<string, number | null>;   // news, vix, trend, curve
}

export interface Order {
  ticker: string;
  side: 'BUY' | 'SELL';
  shares: number;
  notional: number;
  price: number;
  fill_price: number;
  slices: number;
  fees_usd: number;
  expected_cost_bps: number;
  time?: string;
  weight_delta?: number;
  participation?: number;
  slippage_bps?: number;
  commission_usd?: number;
}

export interface ExecutionInfo {
  orders: Order[];
  blotter: Order[];
  turnover: number;
  estimated_cost_usd: number;
  nav: number;
  blocked: boolean;
  blocked_reason: string;
  warnings: string[];
}

export interface BootstrapInfo {
  var: number;
  es: number;
  mean_return: number;
  n_sims: number;
  horizon: number;
  elapsed_ms: number;
  engine: string;
}

export interface RiskInfo {
  status: 'APPROVED' | 'ADJUSTED' | 'REJECTED';
  approved: boolean;
  final_exposure: number;
  initial_cvar: number;
  limits: { max_cvar: number; max_drawdown: number; confidence: number };
  engine: string;
  notes: string[];
  bootstrap: BootstrapInfo | null;
}

export interface ForecastInfo {
  status: 'accepted' | 'rejected' | 'unavailable' | 'disabled';
  kind?: string | null;
  reason?: string | null;
  ic_forecast?: number | null;
  ic_baseline?: number | null;
  n_obs: number;
  min_ic: number;
}

export interface AlphaInfo {
  model: string;
  optimizer: string;
  scores: Record<string, number>;
  forecast: ForecastInfo;
  raw_weights: Record<string, number>;
}

export interface AllocationRow {
  ticker: string;
  weight: number;
  amount: number;
  shares: number;
  price: number;
  score: number;
}

export interface ChartsData {
  dates: string[];
  performance: Record<string, number[]>;
  drawdown: number[];
  histogram: { edges: number[]; counts: number[]; var: number; cvar: number };
  correlation: { tickers: string[]; matrix: number[][] };
  risk_contribution: Record<string, { weight: number; risk: number }>;
}

export interface BacktestMetrics {
  total_return: number;
  ann_return: number;
  ann_volatility: number;
  sharpe: number;
  max_drawdown: number;
  avg_turnover: number;
  total_costs: number;
}

export interface BacktestInfo {
  dates: string[];
  strategy: number[];
  benchmark: number[];
  metrics: BacktestMetrics;
  benchmark_metrics: BacktestMetrics;
  lookback: number;
  rebalance: number;
  cost_bps: number;
  n_rebalances: number;
}

export interface VarBacktest {
  confidence: number;
  n: number;
  available: boolean;
  reason?: string;
  expected?: number;
  exceedances?: number;
  rate?: number;
  lr?: number;
  p_value?: number;
  passed?: boolean;
}

export interface ValidationInfo {
  var_backtests: VarBacktest[];
  forecast: ForecastInfo;
}

export interface DecisionRecord {
  id: number;
  ts: string;
  status: string;
  regime: string;
  exposure: number;
  cvar: number;
  notes: string[];
  weights: Record<string, number>;
}

export interface PipelineResult {
  type: 'result';
  request_id?: string | null;   // echoed back when the result answers a configuration request
  cycle: number;
  data_version: string;
  timestamp: string;
  latency_ms: number;
  capital: number;
  nav: number;
  pnl: number;
  pnl_pct: number;
  cash_balance: number;
  allocation_base: number;
  allocation: AllocationRow[];
  invested_amount: number;
  cash_amount: number;
  charts: ChartsData;
  tickers: string[];
  tickers_count: number;
  proposed_weights: Record<string, number>;
  macro_regime: MarketRegime;
  portfolio_cvar: number;
  risk_veto_approved: boolean;
  engine_used: string;
  status: PipelineStatus;
  data_source: 'yfinance' | 'synthetic';
  as_of: string;
  trading_enabled: boolean;
  metrics: RiskMetrics;
  macro: MacroInfo;
  alpha: AlphaInfo;
  risk: RiskInfo;
  validation: ValidationInfo;
  backtest: BacktestInfo | null;
  execution: ExecutionInfo;
  history: DecisionRecord[];
  agents: AgentNode[];
  logs: Omit<LogEntry, 'id'>[];
}

/** Light message sent by the backend while nothing changed. */
export interface Heartbeat {
  type: 'heartbeat';
  timestamp: string;
  cycle: number;
  data_version: string | null;
  next_refresh_s: number;
  request_id?: string | null;
}
