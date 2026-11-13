import React from 'react';
import { BacktestInfo, BacktestMetrics } from '../types';
import { money, pct } from '../utils/format';
import LineChart from '../charts/LineChart';
import Card, { Empty } from './Card';

interface BacktestPanelProps {
  backtest: BacktestInfo | null;
  capital: number;
}

const ROWS: { label: string; get: (m: BacktestMetrics) => string }[] = [
  { label: 'Total return', get: (m) => pct(m.total_return) },
  { label: 'Annualized return', get: (m) => pct(m.ann_return) },
  { label: 'Annualized volatility', get: (m) => pct(m.ann_volatility) },
  { label: 'Sharpe ratio', get: (m) => m.sharpe.toFixed(2) },
  { label: 'Maximum drawdown', get: (m) => pct(m.max_drawdown) },
  { label: 'Turnover per rebalance', get: (m) => pct(m.avg_turnover, 0) },
];

/** Out-of-sample walk-forward backtest: the honest counterpart of the in-sample performance chart. */
export const BacktestPanel: React.FC<BacktestPanelProps> = ({ backtest, capital }) => (
  <Card
    title="Walk-forward backtest (out-of-sample)"
    subtitle={
      backtest
        ? `Weights are rebuilt every ${backtest.rebalance} days using only the previous ${backtest.lookback} days. ` +
          `Costs: ${backtest.cost_bps.toFixed(0)} bps per unit of turnover.`
        : undefined
    }
  >
    {!backtest ? (
      <Empty text="Not enough history for a walk-forward backtest." />
    ) : (
      <div className="grid grid-cols-1 xl:grid-cols-[1.6fr_1fr] gap-6">
        <LineChart
          dates={backtest.dates}
          series={[
            { name: 'Strategy', values: backtest.strategy, color: '#0e7490', width: 2.4 },
            { name: 'Equal weight', values: backtest.benchmark, color: '#6b8797', width: 1.6, dashed: true },
          ]}
          baseline={100}
          format={(v) => v.toFixed(0)}
          height={260}
        />
        <div>
          <table className="w-full text-sm num">
            <thead>
              <tr className="text-left text-[11px] uppercase tracking-wider text-ink-mute border-b border-glacier-200">
                <th className="py-2 font-medium" />
                <th className="font-medium text-right">Strategy</th>
                <th className="font-medium text-right">Equal weight</th>
              </tr>
            </thead>
            <tbody>
              {ROWS.map((r) => (
                <tr key={r.label} className="border-b border-glacier-100">
                  <td className="py-2 text-ink-soft">{r.label}</td>
                  <td className="text-right font-medium">{r.get(backtest.metrics)}</td>
                  <td className="text-right text-ink-soft">{r.get(backtest.benchmark_metrics)}</td>
                </tr>
              ))}
              <tr>
                <td className="py-2 text-ink-soft">Costs paid</td>
                <td className="text-right font-medium">{money(backtest.metrics.total_costs * capital)}</td>
                <td className="text-right text-ink-soft">{money(backtest.benchmark_metrics.total_costs * capital)}</td>
              </tr>
            </tbody>
          </table>
          <p className="text-[11px] text-ink-mute mt-3">
            {backtest.n_rebalances} rebalances. The strategy uses the momentum / mean-reversion signals, the
            optimizer and the risk limits; costs are shown for the current amount.
          </p>
        </div>
      </div>
    )}
  </Card>
);

export default BacktestPanel;
