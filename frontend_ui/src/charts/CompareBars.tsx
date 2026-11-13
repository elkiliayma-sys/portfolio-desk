import React from 'react';

export interface CompareItem {
  label: string;
  a: number;
  b: number;
}

interface CompareBarsProps {
  items: CompareItem[];
  aName: string;
  bName: string;
  format: (v: number) => string;
}

export const CompareBars: React.FC<CompareBarsProps> = ({ items, aName, bName, format }) => {
  const max = Math.max(...items.flatMap((i) => [Math.abs(i.a), Math.abs(i.b)]), 1e-9);
  const w = (v: number) => `${(Math.abs(v) / max) * 100}%`;
  return (
    <div>
      <div className="flex gap-4 text-xs text-ink-soft mb-3">
        <span className="flex items-center gap-1.5"><span className="w-3 h-2 rounded bg-glacier-300" />{aName}</span>
        <span className="flex items-center gap-1.5"><span className="w-3 h-2 rounded bg-glacier-700" />{bName}</span>
      </div>
      <div className="space-y-3">
        {items.map((it) => (
          <div key={it.label} className="grid grid-cols-[56px_1fr] items-center gap-3">
            <span className="text-xs font-medium text-ink-soft">{it.label}</span>
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <div className="h-2 rounded bg-glacier-300" style={{ width: w(it.a) }} />
                <span className="text-[11px] text-ink-mute num">{format(it.a)}</span>
              </div>
              <div className="flex items-center gap-2">
                <div className={`h-2 rounded ${it.b < 0 ? 'bg-warn' : 'bg-glacier-700'}`} style={{ width: w(it.b) }} />
                <span className="text-[11px] text-ink-soft num">{format(it.b)}</span>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

export default CompareBars;
