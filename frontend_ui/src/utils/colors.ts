/** Glacier-themed palette used for assets and chart series. */
export const SERIES_COLORS = [
  '#0e7490', '#2b94b8', '#14b8a6', '#4f46e5', '#d97706',
  '#7c3aed', '#0891b2', '#65a30d', '#db2777', '#475569',
];
export const CASH_COLOR = '#b8cdd8';
export const PORTFOLIO_COLOR = '#0b2a3c';

/** Color of the i-th asset (cycles through the palette). */
export const colorAt = (i: number): string => SERIES_COLORS[i % SERIES_COLORS.length];
