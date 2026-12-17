"use client";

import { useEffect, useState } from "react";
import { BOARD_CONFIG, SIGNAL_KEYS } from "@/lib/gpio-config.generated";
import { api } from "@/lib/api";
import {
  classifyDataSource,
  gpioLabel,
  signalValue,
  telemetryAgeMs,
} from "@/lib/hardware-lab";
import { ConnectionBadge, GateStateBadge } from "@/components/StatusBadge";
import { useRealtime } from "@/lib/realtime";
import type { Device, DeviceEvent, GateState } from "@/lib/types";

interface Props {
  device: Device | undefined;
}

export function LiveDiagnosticsPanel({ device }: Props) {
  const { connected } = useRealtime();
  const [events, setEvents] = useState<DeviceEvent[]>([]);
  const [notes, setNotes] = useState<string[]>([]);
  const [effective, setEffective] = useState<GateState | null>(null);

  useEffect(() => {
    if (!device) return;
    let cancelled = false;
    (async () => {
      try {
        const [diag, ev] = await Promise.all([
          api.diagnostics(device.id),
          api.events({ page_size: 12 }),
        ]);
        if (cancelled) return;
        setNotes(diag.notes);
        setEffective(diag.effective_ui_state as GateState);
        setEvents(
          ev.items.filter(
            (e) => !e.device_id || e.device_id === device.id,
          ),
        );
      } catch {
        /* keep last */
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [device?.id, device?.last_telemetry?.timestamp, connected]);

  if (!device) {
    return <p className="text-sm text-gateos-muted">Select a device.</p>;
  }

  const telemetry = device.last_telemetry;
  const sensors = telemetry?.sensors ?? null;
  const age = telemetryAgeMs(telemetry);
  const source = classifyDataSource(device);
  const offline = device.connection_status !== "ONLINE";

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Connectivity" value={device.connection_status} />
        <Stat label="API WebSocket" value={connected ? "connected" : "offline"} />
        <Stat
          label="Last heartbeat"
          value={
            device.last_heartbeat_at
              ? new Date(device.last_heartbeat_at).toLocaleTimeString()
              : "never"
          }
        />
        <Stat
          label="Telemetry age"
          value={age == null ? "n/a" : `${Math.round(age / 1000)}s`}
        />
      </div>

      <div className="rounded-2xl border border-gateos-border bg-gateos-panel/40 p-5">
        <div className="flex flex-wrap items-center gap-3">
          <ConnectionBadge status={device.connection_status} />
          <GateStateBadge state={effective ?? device.reported_state} />
          <span className="font-mono text-[10px] uppercase text-gateos-muted">
            source={source}
          </span>
          {offline && (
            <span className="rounded bg-amber-900/50 px-2 py-0.5 font-mono text-[10px] uppercase text-amber-100">
              Values may be last-known
            </span>
          )}
        </div>
        <p className="mt-3 text-sm text-gateos-muted">
          Simulated vs hardware is inferred from device type / external_id. Missing sensor keys
          are shown as UNKNOWN — never assumed clear.
        </p>
      </div>

      <section>
        <h3 className="mb-3 text-lg text-white">GPIO / signal table</h3>
        <div className="overflow-hidden rounded-2xl border border-gateos-border">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-gateos-border bg-black/20 font-mono text-[10px] uppercase text-gateos-muted">
              <tr>
                <th className="px-4 py-3 font-normal">Signal</th>
                <th className="px-4 py-3 font-normal">GPIO</th>
                <th className="px-4 py-3 font-normal">Dir</th>
                <th className="px-4 py-3 font-normal">Value</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gateos-border bg-gateos-panel/40">
              {SIGNAL_KEYS.map((key) => {
                const cfg = BOARD_CONFIG.signals[key];
                const v = signalValue(sensors, key);
                return (
                  <tr key={key}>
                    <td className="px-4 py-2.5 text-white">{cfg.label}</td>
                    <td className="px-4 py-2.5 font-mono text-xs text-gateos-muted">
                      {gpioLabel(key)}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-xs text-gateos-muted">
                      {cfg.direction}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-xs">
                      {v === null ? (
                        <span className="text-zinc-400">UNKNOWN</span>
                      ) : v ? (
                        <span className="text-emerald-300">HIGH</span>
                      ) : (
                        <span className="text-gateos-muted">LOW</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <section className="grid gap-6 lg:grid-cols-2">
        <div>
          <h3 className="mb-3 text-lg text-white">Diagnostics notes</h3>
          <ul className="space-y-2">
            {notes.map((n) => (
              <li
                key={n}
                className="rounded-lg border border-gateos-border bg-black/20 px-3 py-2 text-sm text-gateos-muted"
              >
                {n}
              </li>
            ))}
            {notes.length === 0 && (
              <li className="text-sm text-gateos-muted">No notes.</li>
            )}
          </ul>
          {device.last_error && (
            <p className="mt-3 rounded-lg border border-rose-800 bg-rose-950/30 px-3 py-2 text-sm text-rose-200">
              Last error: {device.last_error}
            </p>
          )}
        </div>
        <div>
          <h3 className="mb-3 text-lg text-white">Recent hardware events</h3>
          <div className="divide-y divide-gateos-border overflow-hidden rounded-2xl border border-gateos-border bg-gateos-panel/40">
            {events.map((e) => (
              <div key={e.id} className="px-4 py-3">
                <div className="flex justify-between gap-3">
                  <p className="font-mono text-[11px] uppercase text-gateos-accent">
                    {e.event_type}
                  </p>
                  <p className="font-mono text-[10px] text-gateos-muted">
                    {new Date(e.occurred_at).toLocaleTimeString()}
                  </p>
                </div>
                <p className="mt-1 text-sm text-gateos-muted">{e.message || "—"}</p>
              </div>
            ))}
            {events.length === 0 && (
              <p className="px-4 py-8 text-center text-sm text-gateos-muted">No events.</p>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-gateos-border bg-gateos-panel/60 px-4 py-3">
      <p className="font-mono text-[10px] uppercase tracking-wide text-gateos-muted">{label}</p>
      <p className="mt-1 font-mono text-sm text-white">{value}</p>
    </div>
  );
}
