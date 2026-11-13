import React from 'react';
import { AlphaInfo, AllocationRow } from '../types';
import { OPTIMIZER_LABEL, money, pct } from '../utils/format';
import { CASH_COLOR, colorAt } from '../utils/colors';
import DonutChart from '../charts/DonutChart';
import Card, { Empty } from './Card';

interface AllocationPanelProps {
  allocation: AllocationRow[] | null;
  capital: number | null;
  cashAmount: number;
  investedAmount: number;
  alpha: AlphaInfo | null;
  tickers: string[];   // asset order, used to keep one color per asset across all charts
}

/** Table and donut showing how the capital is split between the assets and cash. */
export const AllocationPanel: React.FC<AllocationPanelProps> = ({
  allocation, capital, cashAmount, investedAmount, alpha, tickers,
}) => {
  if (!allocation || !capital) {
    return (
      <Card title="Capital allocation">
        <Empty />
      </Card>
    );
  }

  const colorOf = (t: string) => colorAt(Math.max(tickers.indexOf(t), 0));
  const cashWeight = capital > 0 ? cashAmount / capital : 0;
  const items = [
    ...allocation.map((a) => ({ label: a.ticker, value: a.amount, color: colorOf(a.ticker) })),
    { label: 'Cash', value: Math.max(cashAmount, 0), color: CASH_COLOR },
  ];

  return (
    <Card
      title="Capital allocation"
      subtitle={alpha ? `Weights: ${OPTIMIZER_LABEL[alpha.optimizer] ?? alpha.optimizer} · Signals: ${alpha.model}` : undefined}
      right={<span className="num">Capital {money(capital)}</span>}
    >
      <div className="grid grid-cols-1 md:grid-cols-[220px_1fr] gap-6 items-center">
        <DonutChart items={items} centerTop="Invested" centerBottom={money(investedAmount)} />

        <div className="overflow-x-auto">
          <table className="w-full text-sm num">
            <thead>
              <tr className="text-left text-[11px] uppercase tracking-wider text-ink-mute border-b border-glacier-200">
                <th className="py-2 font-medium">Asset</th>
                <th className="font-medium text-right">Weight</th>
                <th className="font-medium text-right">Amount</th>
                <th className="font-medium text-right">Shares</th>
                <th className="font-medium text-right">Price</th>
                <th className="font-medium text-right">Signal score</th>
              </tr>
            </thead>
            <tbody>
              {allocation.map((a) => (
                <tr key={a.ticker} className="border-b border-glacier-100">
                  <td className="py-2">
                    <span className="inline-block w-2.5 h-2.5 rounded-sm mr-2 align-middle" style={{ background: colorOf(a.ticker) }} />
                    <span className="font-medium">{a.ticker}</span>
                  </td>
                  <td className="text-right">{pct(a.weight, 1)}</td>
                  <td className="text-right font-medium">{money(a.amount)}</td>
                  <td className="text-right text-ink-soft">{a.shares.toLocaleString('en-US')}</td>
                  <td className="text-right text-ink-soft">{a.price.toFixed(2)}</td>
                  <td className={`text-right ${a.score >= 0 ? 'text-ok' : 'text-danger'}`}>
                    {a.score >= 0 ? '+' : ''}{a.score.toFixed(2)}
                  </td>
                </tr>
              ))}
              <tr className="border-b border-glacier-100">
                <td className="py-2">
                  <span className="inline-block w-2.5 h-2.5 rounded-sm mr-2 align-middle" style={{ background: CASH_COLOR }} />
                  <span className="font-medium">Cash</span>
                </td>
                <td className="text-right">{pct(cashWeight, 1)}</td>
                <td className="text-right font-medium">{money(cashAmount)}</td>
                <td className="text-right text-ink-mute">-</td>
                <td className="text-right text-ink-mute">-</td>
                <td className="text-right text-ink-mute">-</td>
              </tr>
              <tr className="font-semibold">
                <td className="py-2">Total</td>
                <td className="text-right">100.0%</td>
                <td className="text-right">{money(capital)}</td>
                <td colSpan={3} />
              </tr>
            </tbody>
          </table>
          <p className="text-[11px] text-ink-mute mt-2">
            Share counts are rounded down; the remainder stays in cash. The cash share depends on the macro
            regime and on any exposure reduction applied by risk control.
          </p>
        </div>
      </div>
    </Card>
  );
};

export default AllocationPanel;
