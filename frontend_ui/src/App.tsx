import React, { useEffect, useRef, useState } from 'react';
import NavBar from './components/NavBar';
import DashboardPage from './pages/DashboardPage';
import { defaultWsUrl, useWebSocket } from './hooks/useWebSocket';
import { useHashRoute } from './hooks/useHashRoute';
import { LogEntry, PipelineResult } from './types';

const MAX_LOGS = 150;                 // number of log lines kept in memory
const PENDING_TIMEOUT_MS = 30_000;    // stop showing "running" after 30 s at most

export const App: React.FC = () => {
  const route = useHashRoute();
  const { data, heartbeat, isConnected, error, sendMessage } = useWebSocket<PipelineResult>(defaultWsUrl());
  const [logs, setLogs] = useState<LogEntry[]>([]);
  const [pendingId, setPendingId] = useState<string | null>(null);   // id of the configuration being computed
  const seq = useRef<number>(0);                                       // unique id generator for log lines
  const timer = useRef<number | undefined>(undefined);

  // The WebSocket lives here, so it stays connected when switching between pages.
  useEffect(() => {
    if (!data) return;
    // Accumulate the log lines sent with every full result.
    if (Array.isArray(data.logs) && data.logs.length > 0) {
      const fresh: LogEntry[] = data.logs.map((l) => ({ ...l, id: String(++seq.current) }));
      setLogs((prev) => [...prev, ...fresh].slice(-MAX_LOGS));
    }
    // The backend echoes our request id on the result that answers our configuration request.
    if (pendingId && data.request_id === pendingId) {
      setPendingId(null);
      window.clearTimeout(timer.current);
    }
  }, [data]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => () => window.clearTimeout(timer.current), []);

  /** Send the new assets and amount to the backend. */
  const applyConfig = (tickers: string[], capital: number) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    setPendingId(id);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setPendingId(null), PENDING_TIMEOUT_MS);
    sendMessage({ action: 'set_tickers', tickers, capital, request_id: id });
  };

  return (
    <div className="min-h-screen font-sans text-ink">
      <NavBar route={route} isConnected={isConnected} data={data} heartbeatTime={heartbeat?.timestamp ?? null} />
      <main className="max-w-[1320px] mx-auto px-6 py-8">
         <DashboardPage
            data={data}
            logs={logs}
            isConnected={isConnected}
            error={error}
            pending={pendingId !== null}
            onApply={applyConfig}
          />
      </main>
    </div>
  );
};

export default App;
