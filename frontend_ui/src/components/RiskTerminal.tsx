import React, { useEffect, useRef } from 'react';
import { LogEntry } from '../types';
import Card from './Card';

interface RiskTerminalProps {
  logs: LogEntry[];
}

const LEVEL_STYLE: Record<LogEntry['level'], string> = {
  INFO: 'text-glacier-700',
  WARNING: 'text-warn',
  CRITICAL: 'text-danger font-bold',
};

/** Scrollable event log of the pipeline. */
export const RiskTerminal: React.FC<RiskTerminalProps> = ({ logs }) => {
  const boxRef = useRef<HTMLDivElement | null>(null);
  const stick = useRef<boolean>(true); // true while the user is reading the bottom of the log

  // Follow the bottom of the log INSIDE the box only. We never call scrollIntoView, which would
  // scroll the whole page, and we stop following if the user scrolls up to read older entries.
  useEffect(() => {
    const el = boxRef.current;
    if (el && stick.current) el.scrollTop = el.scrollHeight;
  }, [logs]);

  const onScroll = () => {
    const el = boxRef.current;
    if (el) stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 40;
  };

  return (
    <Card title="Event log" subtitle="Live pipeline events" right={`${logs.length} entries`}>
      <div
        ref={boxRef}
        onScroll={onScroll}
        className="h-72 overflow-y-auto rounded-xl bg-white/70 border border-glacier-200 p-3 font-mono text-[12px] leading-relaxed"
      >
        {logs.length === 0 ? (
          <div className="text-ink-mute">Waiting for events...</div>
        ) : (
          logs.map((log) => (
            <div key={log.id} className="flex gap-2">
              <span className="text-ink-mute shrink-0">{log.timestamp}</span>
              <span className={`shrink-0 w-[70px] ${LEVEL_STYLE[log.level]}`}>{log.level}</span>
              {log.agentId && <span className="text-glacier-500 shrink-0 w-[68px]">{log.agentId}</span>}
              <span className="text-ink">{log.message}</span>
            </div>
          ))
        )}
      </div>
    </Card>
  );
};

export default RiskTerminal;
