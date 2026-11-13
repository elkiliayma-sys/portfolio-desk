import React, { useState } from 'react';
import { money } from '../utils/format';

interface ControlPanelProps {
  initialTickers: string[];
  initialCapital: number;
  onApply: (tickers: string[], capital: number) => void;
  disabled?: boolean;   // true while the backend is unreachable
  loading?: boolean;    // true while a new configuration is being computed
}

const PRESETS = [10_000, 50_000, 100_000, 500_000, 1_000_000];

/** "aapl, msft  nvda" -> ["AAPL", "MSFT", "NVDA"] (upper-cased and de-duplicated). */
const parseTickers = (text: string): string[] =>
  Array.from(new Set(text.split(/[\s,;]+/).map((t) => t.trim().toUpperCase()).filter(Boolean)));

/** "100,000" -> 100000 (every non-digit character is ignored). */
const parseCapital = (text: string): number => Number(text.replace(/[^\d]/g, '')) || 0;

/** Form to choose the assets and the amount to invest. */
export const ControlPanel: React.FC<ControlPanelProps> = ({
  initialTickers, initialCapital, onApply, disabled, loading,
}) => {
  const [tickerText, setTickerText] = useState<string>(initialTickers.join(', '));
  const [capitalText, setCapitalText] = useState<string>(initialCapital.toLocaleString('en-US'));

  const tickers = parseTickers(tickerText);
  const capital = parseCapital(capitalText);

  // Basic validation shown next to the form
  let problem: string | null = null;
  if (tickers.length === 0) problem = 'Enter at least one ticker.';
  else if (tickers.length > 20) problem = 'Maximum 20 assets.';
  else if (capital < 1000) problem = 'The minimum amount is $1,000.';

  const submit = () => {
    if (!problem) onApply(tickers, capital);
  };

  return (
    <section className="glass p-5">
      <div className="grid grid-cols-1 lg:grid-cols-[1fr_280px_auto] gap-4 items-end">
        <label className="block">
          <span className="card-title">Assets</span>
          <input
            value={tickerText}
            onChange={(e) => setTickerText(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && submit()}
            placeholder="AAPL, MSFT, NVDA..."
            className="input-glass w-full mt-2 font-mono"
          />
        </label>

        <label className="block">
          <span className="card-title">Amount to invest (USD)</span>
          <input
            value={capitalText}
            onChange={(e) => {
              const v = parseCapital(e.target.value);
              setCapitalText(v ? v.toLocaleString('en-US') : '');
            }}
            onKeyDown={(e) => e.key === 'Enter' && submit()}
            inputMode="numeric"
            className="input-glass w-full mt-2 num"
          />
        </label>

        <button onClick={submit} disabled={disabled || loading || problem !== null} className="btn-primary h-[38px]">
          {loading ? 'Running analysis...' : 'Run analysis'}
        </button>
      </div>

      <div className="flex flex-wrap items-center gap-2 mt-3">
        <span className="text-xs text-ink-mute mr-1">Quick amounts</span>
        {PRESETS.map((p) => (
          <button key={p} className="btn-ghost num" onClick={() => setCapitalText(p.toLocaleString('en-US'))}>
            {money(p)}
          </button>
        ))}
        <span className="text-xs text-ink-mute ml-auto">
          {problem ? <span className="text-danger">{problem}</span> : `${tickers.length} asset(s) · ${money(capital)}`}
        </span>
      </div>
    </section>
  );
};

export default ControlPanel;
