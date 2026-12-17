"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { useAuth } from "./auth";
import { wsUrl } from "./api";
import type { Command, Device, Gate, WsMessage } from "./types";

interface RealtimeState {
  connected: boolean;
  lastEvent: WsMessage | null;
  gates: Record<string, Gate>;
  devices: Record<string, Device>;
  commands: Record<string, Command>;
  upsertGates: (items: Gate[]) => void;
  upsertDevices: (items: Device[]) => void;
}

const RealtimeContext = createContext<RealtimeState | null>(null);

export function RealtimeProvider({ children }: { children: ReactNode }) {
  const { accessToken, orgId, ready } = useAuth();
  const [connected, setConnected] = useState(false);
  const [lastEvent, setLastEvent] = useState<WsMessage | null>(null);
  const [gates, setGates] = useState<Record<string, Gate>>({});
  const [devices, setDevices] = useState<Record<string, Device>>({});
  const [commands, setCommands] = useState<Record<string, Command>>({});
  const wsRef = useRef<WebSocket | null>(null);

  const upsertGates = useCallback((items: Gate[]) => {
    setGates((prev) => {
      const next = { ...prev };
      for (const g of items) next[g.id] = { ...next[g.id], ...g };
      return next;
    });
  }, []);

  const upsertDevices = useCallback((items: Device[]) => {
    setDevices((prev) => {
      const next = { ...prev };
      for (const d of items) next[d.id] = { ...next[d.id], ...d };
      return next;
    });
  }, []);

  useEffect(() => {
    if (!ready || !accessToken || !orgId) {
      wsRef.current?.close();
      wsRef.current = null;
      setConnected(false);
      return;
    }

    let cancelled = false;
    let pingTimer: ReturnType<typeof setInterval> | undefined;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;

    const connect = () => {
      if (cancelled) return;
      const ws = new WebSocket(wsUrl(accessToken, orgId));
      wsRef.current = ws;

      ws.onopen = () => {
        setConnected(true);
        pingTimer = setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) ws.send("ping");
        }, 25000);
      };

      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data) as WsMessage;
          setLastEvent(msg);
          if (msg.event === "gate.updated" && msg.data?.id) {
            setGates((prev) => ({
              ...prev,
              [String(msg.data.id)]: {
                ...(prev[String(msg.data.id)] || {}),
                ...msg.data,
              } as Gate,
            }));
          }
          if (msg.event === "device.updated" && msg.data?.id) {
            setDevices((prev) => ({
              ...prev,
              [String(msg.data.id)]: {
                ...(prev[String(msg.data.id)] || {}),
                ...msg.data,
              } as Device,
            }));
          }
          if (msg.event === "command.updated" && msg.data?.id) {
            setCommands((prev) => ({
              ...prev,
              [String(msg.data.id)]: {
                ...(prev[String(msg.data.id)] || {}),
                ...msg.data,
              } as Command,
            }));
          }
          if (msg.event === "telemetry" && msg.data?.device_id) {
            const deviceId = String(msg.data.device_id);
            const telemetry = msg.data.telemetry as Device["last_telemetry"];
            setDevices((prev) => {
              const existing = prev[deviceId];
              if (!existing) return prev;
              return {
                ...prev,
                [deviceId]: {
                  ...existing,
                  last_telemetry: telemetry,
                  reported_state: telemetry?.gate_state ?? existing.reported_state,
                },
              };
            });
            if (telemetry?.gate_state != null || telemetry?.position_pct != null) {
              setGates((prev) => {
                let changed = false;
                const next = { ...prev };
                for (const [id, gate] of Object.entries(prev)) {
                  if (gate.primary_device_id !== deviceId) continue;
                  next[id] = {
                    ...gate,
                    reported_state: telemetry.gate_state ?? gate.reported_state,
                    position_pct:
                      telemetry.position_pct ?? gate.position_pct,
                  };
                  changed = true;
                }
                return changed ? next : prev;
              });
            }
          }
        } catch {
          // ignore malformed
        }
      };

      ws.onclose = () => {
        setConnected(false);
        if (pingTimer) clearInterval(pingTimer);
        if (!cancelled) retryTimer = setTimeout(connect, 2000);
      };

      ws.onerror = () => {
        ws.close();
      };
    };

    connect();

    return () => {
      cancelled = true;
      if (pingTimer) clearInterval(pingTimer);
      if (retryTimer) clearTimeout(retryTimer);
      wsRef.current?.close();
      wsRef.current = null;
    };
  }, [accessToken, orgId, ready]);

  const value = useMemo(
    () => ({
      connected,
      lastEvent,
      gates,
      devices,
      commands,
      upsertGates,
      upsertDevices,
    }),
    [connected, lastEvent, gates, devices, commands, upsertGates, upsertDevices],
  );

  return <RealtimeContext.Provider value={value}>{children}</RealtimeContext.Provider>;
}

export function useRealtime() {
  const ctx = useContext(RealtimeContext);
  if (!ctx) throw new Error("useRealtime requires RealtimeProvider");
  return ctx;
}
