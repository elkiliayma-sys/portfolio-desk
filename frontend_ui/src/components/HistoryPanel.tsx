import React from 'react';
import { DecisionRecord } from '../types';
import { REGIME_LABEL, STATUS_LABEL, pct } from '../utils/format';
import Card, { Empty } from './Card';

interface HistoryPanelProps {
  history: DecisionRecord[] | null;
}

const REGIME: Record<string, string> = REGIME_LABEL;

/** Audit trail of the risk-control decisions, stored in the database (survives restarts). */
export const HistoryPanel: React.FC<HistoryPanelProps> = ({ history }) => (
  <Card title="Decision history" subtitle="Every analysis is recorded for audit.">
    {!history || history.length === 0 ? (
      <Empty text="No decision recorded yet." />
    ) : (
      <div className="overflow-auto max-h-72">
        <table className="w-full text-xs text-left num">
          <thead className="text-[11px] uppercase tracking-wider text-ink-mute sticky top-0 bg-white/80 backdrop-blur">
            <tr className="border-b border-glacier-200">
              <th className="py-2 pr-2 font-medium">Time</th>
              <th className="pr-2 font-medium">Risk control</th>
              <th className="pr-2 font-medium">Regime</th>
              <th className="pr-2 text-right font-medium">Exposure</th>
              <th className="text-right font-medium">CVaR</th>
            </tr>
          </thead>
          <tbody>
            {history.map((h) => (
              <tr key={h.id} className="border-b border-glacier-100 text-ink">
                <td className="py-1.5 pr-2 text-ink-mute">{h.ts.replace('T', ' ')}</td>
                <td className="pr-2">{STATUS_LABEL[h.status] ?? h.status}</td>
                <td className="pr-2">{REGIME[h.regime] ?? h.regime}</td>
                <td className="pr-2 text-right">{pct(h.exposure, 0)}</td>
                <td className="text-right">{pct(h.cvar)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    )}
  </Card>
);

export default HistoryPanel;
