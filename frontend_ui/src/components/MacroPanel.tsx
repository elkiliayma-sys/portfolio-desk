import React from 'react';
import { MacroInfo } from '../types';
import { REGIME_LABEL, pct } from '../utils/format';
import Card, { Empty } from './Card';

interface MacroPanelProps {
  macro: MacroInfo | null;
}

// Badge colors per market regime
const REGIME_STYLE: Record<string, string> = {
  RISK_ON: 'bg-teal-50 text-ok border-teal-200',
  NEUTRAL: 'bg-glacier-100 text-glacier-800 border-glacier-200',
  RISK_OFF: 'bg-red-50 text-danger border-red-200',
};

const COMPONENT_LABEL: Record<string, string> = {
  news: 'News sentiment',
  vix: 'Volatility index (VIX)',
  trend: 'Equity trend vs 200-day average',
  curve: 'Yield curve (10Y - 3M)',
};

/** Small bar centered on zero: green to the right (favorable), red to the left. */
const ScoreBar: React.FC<{ value: number | null }> = ({ value }) => (
  <div className="relative h-1.5 w-24 rounded bg-glacier-100">
    <div className="absolute left-1/2 top-0 h-1.5 w-px bg-ink-mute" />
    {value !== null && (
      <div
        className={`absolute top-0 h-1.5 rounded ${value >= 0 ? 'bg-ok' : 'bg-danger'}`}
        style={value >= 0
          ? { left: '50%', width: `${Math.min(Math.abs(value), 1) * 50}%` }
          : { right: '50%', width: `${Math.min(Math.abs(value), 1) * 50}%` }}
      />
    )}
  </div>
);

/** Market regime, the indicators it is built from and the headlines. */
export const MacroPanel: React.FC<MacroPanelProps> = ({ macro }) => (
  <Card
    title="Macro context"
    right={
      macro && (
        <span className={`px-2.5 py-1 rounded-full border font-medium ${REGIME_STYLE[macro.market_regime]}`}>
          {REGIME_LABEL[macro.market_regime]}
        </span>
      )
    }
  >
    {!macro ? (
      <Empty />
    ) : (
      <>
        <div className="grid grid-cols-3 gap-3 mb-4">
          <div>
            <div className="text-[11px] text-ink-mute">Sentiment</div>
            <div className="text-lg font-semibold num">
              {macro.macro_sentiment_score >= 0 ? '+' : ''}{macro.macro_sentiment_score.toFixed(2)}
            </div>
          </div>
          <div>
            <div className="text-[11px] text-ink-mute">Max. exposure</div>
            <div className="text-lg font-semibold num">{pct(macro.exposure_multiplier, 0)}</div>
          </div>
          <div>
            <div className="text-[11px] text-ink-mute">Headlines</div>
            <div className="text-lg font-semibold num">{macro.n_headlines}</div>
          </div>
        </div>

        <div className="mb-4 space-y-1.5">
          {Object.entries(macro.components).map(([key, value]) => (
            <div key={key} className="flex items-center justify-between text-xs">
              <span className="text-ink-soft">{COMPONENT_LABEL[key] ?? key}</span>
              <span className="flex items-center gap-3 num">
                <span className="text-ink-mute w-10 text-right">{value === null ? 'n/a' : value.toFixed(2)}</span>
                <ScoreBar value={value} />
              </span>
            </div>
          ))}
        </div>

        {macro.headlines.length === 0 ? (
          <p className="text-sm text-ink-mute">
            No headlines available (news feeds unreachable): the regime defaults to neutral.
          </p>
        ) : (
          <ul className="space-y-2 max-h-52 overflow-y-auto pr-1">
            {macro.headlines.map((h, i) => (
              <li key={i} className="text-xs flex gap-3 items-baseline">
                <span
                  className={`shrink-0 w-7 text-right font-medium num ${
                    h.score > 0 ? 'text-ok' : h.score < 0 ? 'text-danger' : 'text-ink-mute'
                  }`}
                >
                  {h.score > 0 ? '+' : ''}{h.score}
                </span>
                {h.link ? (
                  <a href={h.link} target="_blank" rel="noreferrer" className="text-ink-soft hover:text-glacier-700">
                    {h.title}
                  </a>
                ) : (
                  <span className="text-ink-soft">{h.title}</span>
                )}
              </li>
            ))}
          </ul>
        )}
      </>
    )}
  </Card>
);

export default MacroPanel;
