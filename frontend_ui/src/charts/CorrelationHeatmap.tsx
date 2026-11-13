import React from 'react';

interface CorrelationHeatmapProps {
  tickers: string[];
  matrix: number[][];
}

// Positive: glacier blue; negative: amber. Opacity follows |correlation|.
const cellStyle = (v: number): React.CSSProperties => {
  const a = Math.min(Math.abs(v), 1);
  const rgb = v >= 0 ? '14, 116, 144' : '217, 119, 6';
  return { backgroundColor: `rgba(${rgb}, ${0.08 + a * 0.82})`, color: a > 0.55 ? '#ffffff' : '#0b2a3c' };
};

export const CorrelationHeatmap: React.FC<CorrelationHeatmapProps> = ({ tickers, matrix }) => {
  const n = tickers.length;
  if (n < 2) {
    return <div className="text-sm text-ink-mute py-6 text-center">At least 2 assets are required.</div>;
  }
  return (
    <div className="overflow-x-auto">
      <table className="border-separate border-spacing-1 mx-auto text-xs num">
        <thead>
          <tr>
            <th />
            {tickers.map((t) => (
              <th key={t} className="font-medium text-ink-soft px-1 pb-1">{t}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {tickers.map((row, i) => (
            <tr key={row}>
              <th className="font-medium text-ink-soft pr-2 text-right">{row}</th>
              {tickers.map((col, j) => (
                <td
                  key={col}
                  title={`${row} / ${col} : ${matrix[i][j].toFixed(3)}`}
                  className="w-12 h-10 text-center rounded-md"
                  style={cellStyle(matrix[i][j])}
                >
                  {matrix[i][j].toFixed(2)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <div className="flex items-center justify-center gap-2 mt-3 text-[11px] text-ink-mute">
        <span>-1</span>
        <div
          className="h-2 w-40 rounded"
          style={{ background: 'linear-gradient(90deg, rgba(217,119,6,0.9), rgba(255,255,255,0.4), rgba(14,116,144,0.9))' }}
        />
        <span>+1</span>
      </div>
    </div>
  );
};

export default CorrelationHeatmap;
