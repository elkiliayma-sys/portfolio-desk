import React, { useRef, useState } from 'react';
import { shortDate } from '../utils/format';

export interface LineSeries {
  name: string;
  values: number[];
  color: string;
  width?: number;
  dashed?: boolean;
}

interface LineChartProps {
  dates: string[];
  series: LineSeries[];
  format: (v: number) => string;
  area?: boolean;       // fill between the curve and the baseline
  baseline?: number;    // value of the reference line (e.g. 100 or 0)
  height?: number;
}

const W = 720;
const PADL = 58;
const PADR = 14;
const PADT = 12;
const PADB = 26;

export const LineChart: React.FC<LineChartProps> = ({
  dates, series, format, area = false, baseline, height = 280,
}) => {
  const svgRef = useRef<SVGSVGElement | null>(null);
  const [hidden, setHidden] = useState<string[]>([]);
  const [hover, setHover] = useState<number | null>(null);

  const visible = series.filter((s) => !hidden.includes(s.name));
  const n = dates.length;
  if (n < 2 || series.length === 0) {
    return <div className="text-sm text-ink-mute py-6 text-center">Not enough data.</div>;
  }

  let min = Infinity;
  let max = -Infinity;
  visible.forEach((s) => s.values.forEach((v) => { if (v < min) min = v; if (v > max) max = v; }));
  if (baseline !== undefined) { min = Math.min(min, baseline); max = Math.max(max, baseline); }
  if (!Number.isFinite(min) || !Number.isFinite(max)) { min = 0; max = 1; }
  if (max - min < 1e-9) { max += 1; min -= 1; }
  const padY = (max - min) * 0.06;
  min -= padY;
  max += padY;

  const plotW = W - PADL - PADR;
  const plotH = height - PADT - PADB;
  const x = (i: number) => PADL + (i * plotW) / (n - 1);
  const y = (v: number) => PADT + ((max - v) / (max - min)) * plotH;
  const path = (vals: number[]) => vals.map((v, i) => `${i === 0 ? 'M' : 'L'}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ');

  const yTicks = Array.from({ length: 5 }, (_, k) => min + (k * (max - min)) / 4);
  const xTicks = Array.from({ length: 5 }, (_, k) => Math.round((k * (n - 1)) / 4));
  const base = y(baseline !== undefined ? baseline : min);

  const onMove = (e: React.MouseEvent<SVGSVGElement>) => {
    const el = svgRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const rel = ((e.clientX - rect.left) / rect.width) * W;
    const idx = Math.round(((rel - PADL) / plotW) * (n - 1));
    setHover(Math.max(0, Math.min(n - 1, idx)));
  };

  const toggle = (name: string) =>
    setHidden((h) => (h.includes(name) ? h.filter((v) => v !== name) : [...h, name]));

  return (
    <div>
      <div className="relative">
        <svg
          ref={svgRef}
          viewBox={`0 0 ${W} ${height}`}
          className="w-full h-auto"
          onMouseMove={onMove}
          onMouseLeave={() => setHover(null)}
        >
          {yTicks.map((t, k) => (
            <g key={k}>
              <line x1={PADL} x2={W - PADR} y1={y(t)} y2={y(t)} stroke="#c7e3ee" strokeWidth={1} strokeDasharray="3 4" />
              <text x={PADL - 8} y={y(t) + 4} textAnchor="end" fontSize={11} fill="#6b8797">{format(t)}</text>
            </g>
          ))}
          {xTicks.map((i) => (
            <text key={i} x={x(i)} y={height - 8} textAnchor="middle" fontSize={11} fill="#6b8797">
              {shortDate(dates[i])}
            </text>
          ))}
          {baseline !== undefined && (
            <line x1={PADL} x2={W - PADR} y1={y(baseline)} y2={y(baseline)} stroke="#6b8797" strokeWidth={1} />
          )}
          {visible.map((s) => (
            <g key={s.name}>
              {area && (
                <path
                  d={`${path(s.values)} L${x(n - 1).toFixed(1)},${base.toFixed(1)} L${x(0).toFixed(1)},${base.toFixed(1)} Z`}
                  fill={s.color}
                  opacity={0.16}
                />
              )}
              <path
                d={path(s.values)}
                fill="none"
                stroke={s.color}
                strokeWidth={s.width ?? 1.6}
                strokeDasharray={s.dashed ? '5 4' : undefined}
                strokeLinejoin="round"
              />
            </g>
          ))}
          {hover !== null && (
            <g>
              <line x1={x(hover)} x2={x(hover)} y1={PADT} y2={PADT + plotH} stroke="#0e7490" strokeWidth={1} />
              {visible.map((s) => (
                <circle key={s.name} cx={x(hover)} cy={y(s.values[hover])} r={3.5} fill="#fff" stroke={s.color} strokeWidth={2} />
              ))}
            </g>
          )}
        </svg>

        {hover !== null && (
          <div
            className="absolute top-2 pointer-events-none bg-white/95 border border-glacier-200 rounded-lg shadow-glass px-3 py-2 text-xs"
            style={{
              left: `${(x(hover) / W) * 100}%`,
              transform: hover > n * 0.6 ? 'translateX(calc(-100% - 12px))' : 'translateX(12px)',
            }}
          >
            <div className="font-semibold text-ink mb-1">{dates[hover]}</div>
            {visible.map((s) => (
              <div key={s.name} className="flex items-center gap-2 num">
                <span className="w-2 h-2 rounded-full" style={{ background: s.color }} />
                <span className="text-ink-soft">{s.name}</span>
                <span className="ml-auto pl-3 text-ink">{format(s.values[hover])}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      {series.length > 1 && (
        <div className="flex flex-wrap gap-x-4 gap-y-1 mt-3">
          {series.map((s) => {
            const off = hidden.includes(s.name);
            return (
              <button
                key={s.name}
                onClick={() => toggle(s.name)}
                className={`flex items-center gap-1.5 text-xs transition-opacity ${off ? 'opacity-40' : ''}`}
              >
                <span className="w-3 h-0.5 rounded" style={{ background: s.color, height: 3 }} />
                <span className="text-ink-soft">{s.name}</span>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
};

export default LineChart;
