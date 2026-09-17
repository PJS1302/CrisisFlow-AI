import {
  createContext, useContext, useEffect, useRef, useState,
} from "react";
import type { ReactNode } from "react";

export interface LiveMessage {
  type: string;
  payload: unknown;
  timestamp: string;
}

interface LiveState {
  connected: boolean;
  messages: LiveMessage[];
  /** Increments (debounced) whenever live data arrives — pages refetch on it. */
  version: number;
}

const LiveContext = createContext<LiveState>({
  connected: false, messages: [], version: 0,
});

export const useLive = () => useContext(LiveContext);

/**
 * Single shared WebSocket (via the /ws proxy) for the whole app.
 * Auto-reconnects; safe in non-browser test environments.
 */
export function LiveProvider({ children }: { children: ReactNode }) {
  const [connected, setConnected] = useState(false);
  const [messages, setMessages] = useState<LiveMessage[]>([]);
  const [version, setVersion] = useState(0);
  const debounce = useRef<number | undefined>(undefined);

  useEffect(() => {
    if (typeof WebSocket === "undefined") return;
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    let ws: WebSocket | null = null;
    let closed = false;
    let reconnectTimer: number | undefined;

    const connect = () => {
      ws = new WebSocket(`${proto}//${window.location.host}/ws`);
      ws.onopen = () => setConnected(true);
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data as string) as LiveMessage;
          if (msg.type === "ping") return;
          setMessages((prev) => [msg, ...prev].slice(0, 80));
          window.clearTimeout(debounce.current);
          debounce.current = window.setTimeout(() => setVersion((v) => v + 1), 800);
        } catch { /* ignore malformed frames */ }
      };
      ws.onclose = () => {
        setConnected(false);
        if (!closed) reconnectTimer = window.setTimeout(connect, 3000);
      };
      ws.onerror = () => ws?.close();
    };
    connect();
    return () => {
      closed = true;
      window.clearTimeout(reconnectTimer);
      window.clearTimeout(debounce.current);
      ws?.close();
    };
  }, []);

  return (
    <LiveContext.Provider value={{ connected, messages, version }}>
      {children}
    </LiveContext.Provider>
  );
}
