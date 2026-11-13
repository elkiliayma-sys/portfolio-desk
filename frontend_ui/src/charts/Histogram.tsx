import React from 'react';

interface HistogramProps {
  edges: number[];
  counts: number[];
  varLoss: number;   // positive loss
  cvarLoss: number;  // positive loss
}

const W = 720;
const H = 260;
const PADL = 14;
const PADR = 14;
const PADT = 34;
const PADB = 26;

export const Histogram: React.FC<HistogramProps> = ({ edges, counts, varLoss, cvarLoss }) => {
  if (counts.length === 0) return null;
  const lo = edges[0];
  const hi = edges[edges.length - 1];
  const maxC = Math.max(...counts, 1);
  const plotW = W - PADL - PADR;
  const plotH = H - PADT - PADB;
  const x = (v: number) => PADL + ((v - lo) / (hi - lo)) * plotW;
  const ticks = Array.from({ length: 5 }, (_, k) => lo + (k * (hi - lo)) / 4);

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-auto">
      {counts.map((c, i) => {
        const x0 = x(edges[i]);
        const x1 = x(edges[i + 1]);
        const h = (c / maxC) * plotH;
        const tail = edges[i + 1] <= -varLoss;
        return (
          <rect
            key={i}
            x={x0 + 0.5}
            y={PADT + plotH - h}
            width={Math.max(x1 - x0 - 1, 0)}
            height={h}
            rx={2}
            fill={tail ? '#b4372f' : '#5fb3d0'}
            opacity={tail ? 0.85 : 0.75}
          />
        );
      })}
      <line x1={PADL} x2={W - PADR} y1={PADT + plotH} y2={PADT + plotH} stroke="#6b8797" strokeWidth={1} />
      {ticks.map((t, k) => (
        <text key={k} x={x(t)} y={H - 8} textAnchor="middle" fontSize={11} fill="#6b8797">
          {(t * 100).toFixed(1)}%
        </text>
      ))}
      <line x1={x(-varLoss)} x2={x(-varLoss)} y1={PADT - 6} y2={PADT + plotH} stroke="#b7791f" strokeWidth={1.5} strokeDasharray="4 3" />
      <text x={x(-varLoss) + 5} y={PADT - 14} fontSize={11} fill="#b7791f" fontWeight={600}>VaR 99%</text>
      <line x1={x(-cvarLoss)} x2={x(-cvarLoss)} y1={PADT + 6} y2={PADT + plotH} stroke="#b4372f" strokeWidth={1.5} strokeDasharray="4 3" />
      <text x={x(-cvarLoss) + 5} y={PADT + 4} fontSize={11} fill="#b4372f" fontWeight={600}>CVaR 99%</text>
    </svg>
  );
};

export default Histogram;
