import { useCallback, useEffect, useRef, useState } from 'react';
import { Heartbeat } from '../types';

/**
 * WebSocket URL, relative to the current page (the Vite proxy / FastAPI handles /ws).
 * If the backend requires an API key, set VITE_API_TOKEN in frontend_ui/.env.local.
 * (A key bundled in a web page is only a light protection: it is visible to anyone who opens the page.)
 */
export const defaultWsUrl = (): string => {
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
  const token = import.meta.env.VITE_API_TOKEN as string | undefined;
  const query = token ? `?token=${encodeURIComponent(token)}` : '';
  return `${proto}://${window.location.host}/ws/portfolio${query}`;
};

/**
 * Keeps a WebSocket open and reconnects automatically (with an increasing delay) if it drops.
 *
 * The backend sends two kinds of messages:
 *  - a full result (type "result") only when the underlying data changed -> stored in `data`;
 *  - a tiny heartbeat otherwise -> stored in `heartbeat`, so `data` keeps the same object and
 *    nothing re-renders needlessly.
 */
export const useWebSocket = <T extends { type?: string } = { type?: string }>(url: string) => {
  const [data, setData] = useState<T | null>(null);
  const [heartbeat, setHeartbeat] = useState<Heartbeat | null>(null);
  const [isConnected, setIsConnected] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const ws = useRef<WebSocket | null>(null);

  useEffect(() => {
    let closedByUs = false; // true when the component unmounts: do not reconnect
    let retry = 0;
    let timer: number | undefined;

    const connect = () => {
      const socket = new WebSocket(url);
      ws.current = socket;

      socket.onopen = () => {
        retry = 0;
        setIsConnected(true);
        setError(null);
      };

      socket.onmessage = (event: MessageEvent<string>) => {
        try {
          const parsed = JSON.parse(event.data);
          if (!parsed || typeof parsed !== 'object') return;
          if ('error' in parsed) {
            setError(String(parsed.error)); // the backend reports problems as {"error": "..."}
          } else if (parsed.type === 'heartbeat') {
            setHeartbeat(parsed as Heartbeat);
          } else {
            setError(null);
            setData(parsed as T);
          }
        } catch (err) {
          console.error('Invalid WebSocket message:', err);
        }
      };

      socket.onclose = () => {
        setIsConnected(false);
        if (closedByUs) return;
        retry += 1;
        timer = window.setTimeout(connect, Math.min(1000 * 2 ** retry, 10000)); // back-off, max 10 s
      };

      socket.onerror = () => socket.close();
    };

    connect();
    return () => {
      closedByUs = true;
      if (timer !== undefined) window.clearTimeout(timer);
      ws.current?.close();
    };
  }, [url]);

  /** Send a JSON message to the backend (ignored if the socket is not open). */
  const sendMessage = useCallback((message: unknown) => {
    if (ws.current && ws.current.readyState === WebSocket.OPEN) {
      ws.current.send(JSON.stringify(message));
    }
  }, []);

  return { data, heartbeat, isConnected, error, sendMessage };
};

export default useWebSocket;
