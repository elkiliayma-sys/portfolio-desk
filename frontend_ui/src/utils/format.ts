/** Formatting helpers shared by the interface (US English conventions). */

/** Fraction -> percentage string, e.g. 0.0288 -> "2.88%". */
export const pct = (v: number | null | undefined, digits = 2): string =>
  v === null || v === undefined || Number.isNaN(v) ? '--' : `${(v * 100).toFixed(digits)}%`;

/** Amount in US dollars, e.g. 12750 -> "$12,750". */
export const money = (v: number, digits = 0): string =>
  `$${v.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;

/** "2026-10-11" -> "10/26" (month/year), used on chart axes. */
export const shortDate = (d: string): string => `${d.slice(5, 7)}/${d.slice(2, 4)}`;

/** Labels for the pipeline status codes sent by the backend. */
export const STATUS_LABEL: Record<string, string> = {
  APPROVED: 'Approved',
  ADJUSTED: 'Approved after risk reduction',
  REJECTED_BY_RISK_MANAGER: 'Rejected by risk control',
};

/** Labels for the market regime codes sent by the backend. */
export const REGIME_LABEL: Record<string, string> = {
  RISK_ON: 'Risk-on',
  NEUTRAL: 'Neutral',
  RISK_OFF: 'Risk-off',
};

/** Labels for the portfolio construction methods. */
export const OPTIMIZER_LABEL: Record<string, string> = {
  risk_parity_tilt: 'Risk parity with signal tilt',
  min_variance: 'Minimum variance',
  signal: 'Signal-weighted',
};

/** Labels for the validation status of the forecast model. */
export const FORECAST_LABEL: Record<string, string> = {
  accepted: 'Used',
  rejected: 'Not used',
  unavailable: 'Unavailable',
  disabled: 'Disabled',
};

/** Signed amount in dollars, e.g. -120 -> "-$120", 55 -> "+$55". */
export const signedMoney = (v: number): string => `${v >= 0 ? '+' : '-'}${money(Math.abs(v))}`;

/** Signed percentage, e.g. 0.0123 -> "+1.23%". */
export const signedPct = (v: number, digits = 2): string => `${v >= 0 ? '+' : ''}${(v * 100).toFixed(digits)}%`;
