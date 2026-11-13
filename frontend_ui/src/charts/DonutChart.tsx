import React from 'react';

export interface DonutItem {
  label: string;
  value: number;
  color: string;
}

interface DonutChartProps {
  items: DonutItem[];
  centerTop: string;
  centerBottom: string;
}

export const DonutChart: React.FC<DonutChartProps> = ({ items, centerTop, centerBottom }) => {
  const R = 70;
  const C = 2 * Math.PI * R;
  const total = items.reduce((a, b) => a + Math.max(b.value, 0), 0);
  let acc = 0;

  return (
    <svg viewBox="0 0 200 200" className="w-full max-w-[220px] h-auto mx-auto">
      <circle cx={100} cy={100} r={R} fill="none" stroke="#e3f1f6" strokeWidth={24} />
      {total > 0 &&
        items
          .filter((it) => it.value > 0)
          .map((it) => {
            const len = (it.value / total) * C;
            const el = (
              <circle
                key={it.label}
                cx={100}
                cy={100}
                r={R}
                fill="none"
                stroke={it.color}
                strokeWidth={24}
                strokeDasharray={`${Math.max(len - 1.5, 0)} ${C - Math.max(len - 1.5, 0)}`}
                strokeDashoffset={-acc}
                transform="rotate(-90 100 100)"
              />
            );
            acc += len;
            return el;
          })}
      <text x={100} y={96} textAnchor="middle" fontSize={11} fill="#6b8797">{centerTop}</text>
      <text x={100} y={116} textAnchor="middle" fontSize={17} fontWeight={600} fill="#0b2a3c">{centerBottom}</text>
    </svg>
  );
};

export default DonutChart;
