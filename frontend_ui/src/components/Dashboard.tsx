import React from 'react';
import { RiskInfo, RiskMetrics } from '../types';
import { money, pct } from '../utils/format';

interface DashboardProps {
  metrics: RiskMetrics | null;
  limits?: RiskInfo['limits'];
  capital?: number;
}

/** One KPI tile. `tone` colors the value when a limit is breached (bad) or a value is healthy (good). */
const Kpi: React.FC<{ label: string; value: string; sub?: string; tone?: 'normal' | 'bad' | 'good' }> = ({
  label, value, sub, tone = 'normal',
}) => (
  <div className="glass p-4">
    <div className="card-title">{label}</div>
    <div
      className={`text-[26px] leading-tight font-semibold mt-2 num ${
        tone === 'bad' ? 'text-danger' : tone === 'good' ? 'text-ok' : 'text-ink'
      }`}
    >
      {value}
    </div>
    {sub && <div className="text-xs text-ink-mute mt-1 num">{sub}</div>}
  </div>
);

/** Row of the five headline risk metrics. */
export const Dashboard: React.FC<DashboardProps> = ({ metrics, limits, capital }) => {
  const cvarBreach = metrics && limits ? metrics.cvar > limits.max_cvar : false;
  const ddBreach = metrics && limits ? metrics.maxDrawdown > limits.max_drawdown : false;

  return (
    <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
      <Kpi
        label="CVaR 99%"
        value={metrics ? pct(metrics.cvar) : '--'}
        tone={cvarBreach ? 'bad' : 'normal'}
        sub={
          metrics && capital
            ? `about ${money(metrics.cvar * capital)} per day`
            : limits ? `limit ${pct(limits.max_cvar, 1)}` : undefined
        }
      />
      <Kpi
        label="VaR 99%"
        value={metrics ? pct(metrics.var) : '--'}
        sub={metrics && capital ? `about ${money(metrics.var * capital)} per day` : 'daily loss'}
      />
      <Kpi
        label="Annualized volatility"
        value={metrics ? pct(metrics.volatility) : '--'}
        sub={metrics ? `skewness ${metrics.skewness.toFixed(2)} · kurtosis ${metrics.kurtosis.toFixed(2)}` : undefined}
      />
      <Kpi
        label="Sharpe ratio"
        value={metrics ? metrics.sharpe.toFixed(2) : '--'}
        tone={metrics && metrics.sharpe < 0 ? 'bad' : 'normal'}
        sub="annualized, zero risk-free rate"
      />
      <Kpi
        label="Maximum drawdown"
        value={metrics ? pct(metrics.maxDrawdown) : '--'}
        tone={ddBreach ? 'bad' : 'normal'}
        sub={limits ? `limit ${pct(limits.max_drawdown, 0)}` : undefined}
      />
    </div>
  );
};

export default Dashboard;
