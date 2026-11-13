import React from 'react';
import { ExecutionInfo } from '../types';
import { money, pct, signedMoney, signedPct } from '../utils/format';
import Card, { Empty } from './Card';

interface ExecutionPanelProps {
  execution: ExecutionInfo | null;
  pnl?: number;
  pnlPct?: number;
}

/** Order blotter (most recent fills first), account value and trading costs. */
export const ExecutionPanel: React.FC<ExecutionPanelProps> = ({ execution, pnl, pnlPct }) => (
  <Card
    title="Order execution"
    right={
      execution && (
        <span className="num">
          Account {money(execution.nav)}
          {pnl !== undefined && pnlPct !== undefined && (
            <span className={pnl >= 0 ? 'text-ok' : 'text-danger'}> · {signedMoney(pnl)} ({signedPct(pnlPct)})</span>
          )}
        </span>
      )
    }
  >
    {execution?.blocked && (
      <div className="mb-3 text-xs rounded-lg border border-amber-200 bg-amber-50 text-warn px-3 py-2">
        {execution.blocked_reason}
      </div>
    )}
    {execution && execution.warnings.length > 0 && (
      <ul className="mb-3 text-xs text-warn space-y-1">
        {execution.warnings.map((w, i) => (
          <li key={i}>{w}</li>
        ))}
      </ul>
    )}
    {!execution || execution.blotter.length === 0 ? (
      <Empty text="No orders yet." />
    ) : (
      <>
        <div className="overflow-auto max-h-64">
          <table className="w-full text-xs text-left num">
            <thead className="text-[11px] uppercase tracking-wider text-ink-mute sticky top-0 bg-white/80 backdrop-blur">
              <tr className="border-b border-glacier-200">
                <th className="py-2 pr-2 font-medium">Time</th>
                <th className="pr-2 font-medium">Side</th>
                <th className="pr-2 font-medium">Asset</th>
                <th className="pr-2 text-right font-medium">Qty</th>
                <th className="pr-2 text-right font-medium">Fill price</th>
                <th className="pr-2 text-right font-medium">Notional</th>
                <th className="pr-2 text-right font-medium">Slices</th>
                <th className="pr-2 text-right font-medium">Fees</th>
                <th className="text-right font-medium">Cost (bps)</th>
              </tr>
            </thead>
            <tbody>
              {execution.blotter.map((o, i) => (
                <tr key={i} className="border-b border-glacier-100 text-ink">
                  <td className="py-1.5 pr-2 text-ink-mute">{o.time}</td>
                  <td className={`pr-2 font-semibold ${o.side === 'BUY' ? 'text-ok' : 'text-danger'}`}>
                    {o.side === 'BUY' ? 'Buy' : 'Sell'}
                  </td>
                  <td className="pr-2 font-medium">{o.ticker}</td>
                  <td className="pr-2 text-right">{o.shares.toLocaleString('en-US')}</td>
                  <td className="pr-2 text-right">{o.fill_price.toFixed(2)}</td>
                  <td className="pr-2 text-right">{money(o.notional)}</td>
                  <td className="pr-2 text-right">{o.slices}</td>
                  <td className="pr-2 text-right">{money(o.fees_usd, 2)}</td>
                  <td className="text-right">{o.expected_cost_bps}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-[11px] text-ink-mute mt-2">
          Fill prices include half the spread and market impact based on the asset's average daily volume; a
          commission is added. Last turnover {pct(execution.turnover, 1)}, estimated cost {money(execution.estimated_cost_usd, 2)}.
        </p>
      </>
    )}
  </Card>
);

export default ExecutionPanel;
