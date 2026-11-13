import React from 'react';
import { ForecastInfo, RiskInfo, VarBacktest } from '../types';
import { FORECAST_LABEL, pct } from '../utils/format';
import Card from './Card';

interface ValidationPanelProps {
  forecast: ForecastInfo | null;
  varBacktests: VarBacktest[] | null;
  bootstrap: RiskInfo['bootstrap'] | null;
}

const BADGE: Record<string, string> = {
  accepted: 'bg-teal-50 text-ok border-teal-200',
  rejected: 'bg-amber-50 text-warn border-amber-200',
  unavailable: 'bg-glacier-100 text-ink-soft border-glacier-200',
  disabled: 'bg-glacier-100 text-ink-soft border-glacier-200',
};

const ic = (v: number | null | undefined): string => (v === null || v === undefined ? '--' : v.toFixed(3));

/** Evidence that the models deserve to be trusted: IC test, VaR back-test and stress simulation. */
export const ValidationPanel: React.FC<ValidationPanelProps> = ({ forecast, varBacktests, bootstrap }) => (
  <Card title="Model validation" subtitle="Tests run on data the models did not see.">
    <div className="space-y-6">
      {/* 1. Forecast model */}
      <section>
        <div className="flex items-center justify-between">
          <h4 className="text-sm font-semibold text-ink">Forecast model</h4>
          {forecast && (
            <span className={`text-xs px-2.5 py-1 rounded-full border font-medium ${BADGE[forecast.status]}`}>
              {FORECAST_LABEL[forecast.status]}
            </span>
          )}
        </div>
        {forecast ? (
          <>
            <div className="grid grid-cols-3 gap-3 mt-3 num">
              <div>
                <div className="text-[11px] text-ink-mute">Forecast IC</div>
                <div className="text-lg font-semibold">{ic(forecast.ic_forecast)}</div>
              </div>
              <div>
                <div className="text-[11px] text-ink-mute">Classic signals IC</div>
                <div className="text-lg font-semibold">{ic(forecast.ic_baseline)}</div>
              </div>
              <div>
                <div className="text-[11px] text-ink-mute">Days tested</div>
                <div className="text-lg font-semibold">{forecast.n_obs}</div>
              </div>
            </div>
            <p className="text-xs text-ink-mute mt-2">
              IC = rank correlation between each day's prediction and the next return, trained on the past only.
              The model is used only if its IC is at least {forecast.min_ic.toFixed(2)} and beats the classic signals.
              {forecast.reason ? ` Result: ${forecast.reason}.` : ''}
            </p>
          </>
        ) : null}
      </section>

      {/* 2. VaR back-test */}
      <section>
        <h4 className="text-sm font-semibold text-ink">VaR back-test (Kupiec test)</h4>
        {varBacktests && varBacktests.length > 0 ? (
          <table className="w-full text-sm num mt-2">
            <thead>
              <tr className="text-left text-[11px] uppercase tracking-wider text-ink-mute border-b border-glacier-200">
                <th className="py-2 font-medium">Confidence</th>
                <th className="font-medium text-right">Forecasts</th>
                <th className="font-medium text-right">Expected</th>
                <th className="font-medium text-right">Exceedances</th>
                <th className="font-medium text-right">p-value</th>
                <th className="font-medium text-right">Result</th>
              </tr>
            </thead>
            <tbody>
              {varBacktests.map((t) => (
                <tr key={t.confidence} className="border-b border-glacier-100">
                  <td className="py-2">{pct(t.confidence, 0)}</td>
                  {t.available ? (
                    <>
                      <td className="text-right">{t.n}</td>
                      <td className="text-right text-ink-soft">{t.expected?.toFixed(1)}</td>
                      <td className="text-right">{t.exceedances}</td>
                      <td className="text-right">{t.p_value?.toFixed(3)}</td>
                      <td className={`text-right font-semibold ${t.passed ? 'text-ok' : 'text-danger'}`}>
                        {t.passed ? 'Pass' : 'Fail'}
                      </td>
                    </>
                  ) : (
                    <td colSpan={5} className="text-right text-ink-mute">{t.reason ?? 'Not enough history'}</td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p className="text-sm text-ink-mute mt-2">Waiting for data...</p>
        )}
        <p className="text-xs text-ink-mute mt-2">
          Each day's VaR is estimated from the previous 250 days and compared with the loss that followed. A
          p-value below 0.05 means the model misjudges risk. At 99% few exceedances are expected, so the test has
          limited power.
        </p>
      </section>

      {/* 3. Stress simulation */}
      <section>
        <h4 className="text-sm font-semibold text-ink">Multi-day stress simulation</h4>
        {bootstrap ? (
          <>
            <div className="grid grid-cols-3 gap-3 mt-3 num">
              <div>
                <div className="text-[11px] text-ink-mute">{bootstrap.horizon}-day VaR 99%</div>
                <div className="text-lg font-semibold">{pct(bootstrap.var)}</div>
              </div>
              <div>
                <div className="text-[11px] text-ink-mute">{bootstrap.horizon}-day CVaR 99%</div>
                <div className="text-lg font-semibold">{pct(bootstrap.es)}</div>
              </div>
              <div>
                <div className="text-[11px] text-ink-mute">Simulated paths</div>
                <div className="text-lg font-semibold">{bootstrap.n_sims.toLocaleString('en-US')}</div>
              </div>
            </div>
            <p className="text-xs text-ink-mute mt-2">
              Blocks of 5 consecutive days are resampled from history to build possible {bootstrap.horizon}-day
              paths (computed in {bootstrap.elapsed_ms} ms). Informational: it does not drive the limits.
            </p>
          </>
        ) : (
          <p className="text-sm text-ink-mute mt-2">Not available (portfolio fully in cash or not enough data).</p>
        )}
      </section>
    </div>
  </Card>
);

export default ValidationPanel;
