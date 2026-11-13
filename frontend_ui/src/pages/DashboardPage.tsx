import React from 'react';
import { LogEntry, PipelineResult } from '../types';
import { STATUS_LABEL, REGIME_LABEL, money, pct, signedMoney, signedPct } from '../utils/format';
import { PORTFOLIO_COLOR, colorAt } from '../utils/colors';
import ControlPanel from '../components/ControlPanel';
import Dashboard from '../components/Dashboard';
import AllocationPanel from '../components/AllocationPanel';
import MacroPanel from '../components/MacroPanel';
import AgentGraph from '../components/AgentGraph';
import ExecutionPanel from '../components/ExecutionPanel';
import RiskTerminal from '../components/RiskTerminal';
import BacktestPanel from '../components/BacktestPanel';
import ValidationPanel from '../components/ValidationPanel';
import HistoryPanel from '../components/HistoryPanel';
import Card, { Empty } from '../components/Card';
import LineChart, { LineSeries } from '../charts/LineChart';
import Histogram from '../charts/Histogram';
import CorrelationHeatmap from '../charts/CorrelationHeatmap';
import CompareBars from '../charts/CompareBars';

interface DashboardPageProps {
  data: PipelineResult | null;
  logs: LogEntry[];
  isConnected: boolean;
  error: string | null;
  pending: boolean;                                      // a new configuration is being computed
  onApply: (tickers: string[], capital: number) => void;
}

// Values pre-filled in the form (they match the backend defaults)
const DEFAULT_TICKERS = ['AAPL', 'MSFT', 'NVDA', 'JPM', 'GS'];
const DEFAULT_CAPITAL = 100_000;

// Left border color of the status banner
const STATUS_STYLE: Record<string, string> = {
  APPROVED: 'border-l-ok',
  ADJUSTED: 'border-l-warn',
  REJECTED_BY_RISK_MANAGER: 'border-l-danger',
};

/** Mean of the off-diagonal correlations (a quick diversification indicator). */
const avgCorrelation = (m: number[][]): number | null => {
  const n = m.length;
  if (n < 2) return null;
  let sum = 0;
  let cnt = 0;
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) if (i !== j) { sum += m[i][j]; cnt++; }
  return cnt ? sum / cnt : null;
};

/** Main page: controls, key metrics, allocation, charts, validation, orders and event log. */
export const DashboardPage: React.FC<DashboardPageProps> = ({
  data, logs, isConnected, error, pending, onApply,
}) => {
  const ch = data?.charts;

  // Performance chart: the portfolio is drawn thicker, assets keep their allocation color
  const perfSeries: LineSeries[] = ch
    ? Object.entries(ch.performance).map(([name, values]) =>
        name === 'Portfolio'
          ? { name, values, color: PORTFOLIO_COLOR, width: 2.8 }
          : { name, values, color: colorAt(Math.max(data!.tickers.indexOf(name), 0)), width: 1.3 },
      )
    : [];

  const corrAvg = ch ? avgCorrelation(ch.correlation.matrix) : null;
  const compareItems = ch
    ? Object.entries(ch.risk_contribution).map(([label, v]) => ({ label, a: v.weight, b: v.risk }))
    : [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-ink">Dashboard</h1>
        <p className="text-sm text-ink-mute mt-1">
          Select assets and an amount to invest. The allocation, risk metrics and orders update when new data arrives.
        </p>
      </div>

      <ControlPanel
        initialTickers={DEFAULT_TICKERS}
        initialCapital={DEFAULT_CAPITAL}
        onApply={onApply}
        disabled={!isConnected}
        loading={pending}
      />

      {error && (
        <div className="glass p-3 border-l-4 border-l-danger text-sm text-danger">{error}</div>
      )}

      {!isConnected && !data && (
        <div className="glass p-3 text-sm text-ink-soft">
          Connecting to the backend. Start it with{' '}
          <code className="font-mono text-glacier-700">uvicorn python_backend.api:app --port 8000</code>.
        </div>
      )}

      {data && !data.trading_enabled && (
        <div className="glass p-3 border-l-4 border-l-warn text-sm text-warn">
          Market data is unavailable and simulated prices are in use: the analysis is shown, but no order is executed.
        </div>
      )}

      {data && (
        <div className={`glass p-4 border-l-4 ${STATUS_STYLE[data.status] ?? 'border-l-glacier-300'}`}>
          <div className="flex flex-wrap gap-x-8 gap-y-2 items-center text-sm">
            <span className="font-semibold text-ink">Risk control: {STATUS_LABEL[data.status]}</span>
            <span className="text-ink-soft num">
              Exposure {pct(data.metrics.exposure, 0)} · cash {pct(1 - data.metrics.exposure, 0)}
            </span>
            <span className="text-ink-soft">Market regime: {REGIME_LABEL[data.macro_regime]}</span>
            <span className="text-ink-soft num">
              Account {money(data.nav)}{' '}
              <span className={data.pnl >= 0 ? 'text-ok' : 'text-danger'}>
                ({signedMoney(data.pnl)}, {signedPct(data.pnl_pct)})
              </span>
            </span>
            <span className="ml-auto text-ink-mute text-xs num">
              Cycle {data.cycle} · {data.timestamp} · {data.latency_ms} ms
            </span>
          </div>
        </div>
      )}

      <Dashboard metrics={data?.metrics ?? null} limits={data?.risk.limits} capital={data?.allocation_base} />

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="xl:col-span-2">
          <AllocationPanel
            allocation={data?.allocation ?? null}
            capital={data?.allocation_base ?? null}
            cashAmount={data?.cash_amount ?? 0}
            investedAmount={data?.invested_amount ?? 0}
            alpha={data?.alpha ?? null}
            tickers={data?.tickers ?? []}
          />
        </div>
        <MacroPanel macro={data?.macro ?? null} />
      </div>

      <Card
        title="Cumulative performance (in-sample)"
        subtitle="Base 100. Fixed final weights applied to the whole history, which flatters the result: see the walk-forward backtest below for an out-of-sample view."
      >
        {ch ? (
          <LineChart dates={ch.dates} series={perfSeries} baseline={100} format={(v) => v.toFixed(0)} height={300} />
        ) : (
          <Empty />
        )}
      </Card>

      <BacktestPanel backtest={data?.backtest ?? null} capital={data?.allocation_base ?? DEFAULT_CAPITAL} />

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <Card title="Portfolio drawdown" subtitle="Decline from the previous peak.">
          {ch ? (
            <LineChart
              dates={ch.dates}
              series={[{ name: 'Drawdown', values: ch.drawdown, color: '#b4372f', width: 1.8 }]}
              baseline={0}
              area
              format={(v) => pct(v, 1)}
            />
          ) : (
            <Empty />
          )}
        </Card>

        <Card title="Daily return distribution" subtitle="Red bars: days beyond the 99% VaR.">
          {ch ? (
            <Histogram
              edges={ch.histogram.edges}
              counts={ch.histogram.counts}
              varLoss={ch.histogram.var}
              cvarLoss={ch.histogram.cvar}
            />
          ) : (
            <Empty />
          )}
        </Card>

        <Card
          title="Correlation matrix"
          subtitle="Correlation of daily returns between the selected assets."
          right={corrAvg !== null ? <span className="num">Average {corrAvg.toFixed(2)}</span> : undefined}
        >
          {ch ? <CorrelationHeatmap tickers={ch.correlation.tickers} matrix={ch.correlation.matrix} /> : <Empty />}
        </Card>

        <Card
          title="Weight vs. risk contribution"
          subtitle="The optimizer targets risk contributions: the two bars differ for volatile or correlated assets."
        >
          {ch ? (
            <CompareBars items={compareItems} aName="Weight" bName="Risk contribution" format={(v) => pct(v, 1)} />
          ) : (
            <Empty />
          )}
        </Card>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <ValidationPanel
          forecast={data?.validation.forecast ?? null}
          varBacktests={data?.validation.var_backtests ?? null}
          bootstrap={data?.risk.bootstrap ?? null}
        />
        <HistoryPanel history={data?.history ?? null} />
      </div>

      <AgentGraph agents={data?.agents ?? []} />

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <ExecutionPanel execution={data?.execution ?? null} pnl={data?.pnl} pnlPct={data?.pnl_pct} />
        <RiskTerminal logs={logs} />
      </div>
    </div>
  );
};

export default DashboardPage;
