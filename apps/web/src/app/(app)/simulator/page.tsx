"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { PageHeader } from "@/components/PageHeader";
import { GateVisualizer } from "@/components/GateVisualizer";
import { CommandBar } from "@/components/CommandBar";
import { GateStateBadge } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import { simulatorApi } from "@/lib/simulator";
import { useRealtime } from "@/lib/realtime";
import type { Command, Device, Gate } from "@/lib/types";

const FAULTS = [
  "OBSTRUCTION",
  "PHOTOELECTRIC",
  "SENSOR_MALFUNCTION",
  "MOTOR_JAM",
  "POWER_LOSS",
] as const;

function SimulatorInner() {
  const search = useSearchParams();
  const preferredGate = search.get("gate");
  const { gates, devices, commands, upsertGates, upsertDevices, connected } = useRealtime();
  const [gateId, setGateId] = useState<string | null>(preferredGate);
  const [history, setHistory] = useState<Command[]>([]);
  const [openSec, setOpenSec] = useState(5);
  const [closeSec, setCloseSec] = useState(5);
  const [simMsg, setSimMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [g, d] = await Promise.all([api.gates(), api.devices()]);
        if (cancelled) return;
        upsertGates(g.items);
        upsertDevices(d.items);
        const initial =
          preferredGate && g.items.some((x) => x.id === preferredGate)
            ? preferredGate
            : g.items[0]?.id ?? null;
        setGateId(initial);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Load failed");
      }
      try {
        const info = await simulatorApi.info();
        if (!cancelled) {
          setOpenSec(info.open_duration_sec);
          setCloseSec(info.close_duration_sec);
        }
      } catch {
        // Simulator control API optional when not running locally
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [preferredGate, upsertGates, upsertDevices]);

  useEffect(() => {
    if (!gateId) return;
    let cancelled = false;
    (async () => {
      try {
        const page = await api.commands({ gate_id: gateId });
        if (!cancelled) setHistory(page.items);
      } catch {
        /* ignore */
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [gateId]);

  const gateList = useMemo(
    () => (Object.values(gates) as Gate[]).sort((a, b) => a.name.localeCompare(b.name)),
    [gates],
  );
  const gate = gateId ? gates[gateId] : undefined;
  const device = useMemo(() => {
    if (!gate?.primary_device_id) {
      return (Object.values(devices) as Device[])[0];
    }
    return devices[gate.primary_device_id];
  }, [gate, devices]);

  const offline = !device || device.connection_status !== "ONLINE";
  const telemetry = device?.last_telemetry;
  const state = gate?.reported_state ?? telemetry?.gate_state ?? "UNKNOWN";
  const position =
    gate?.position_pct ?? telemetry?.position_pct ?? (state === "OPEN" ? 100 : 0);
  const sensors = telemetry?.sensors ?? null;

  const liveCommands = useMemo(() => {
    const fromWs = (Object.values(commands) as Command[]).filter(
      (c) => !gateId || c.gate_id === gateId,
    );
    const merged = new Map<string, Command>();
    for (const c of history) merged.set(c.id, c);
    for (const c of fromWs) merged.set(c.id, { ...merged.get(c.id), ...c } as Command);
    return [...merged.values()]
      .sort((a, b) => b.issued_at.localeCompare(a.issued_at))
      .slice(0, 12);
  }, [commands, history, gateId]);

  async function applySpeed() {
    setSimMsg(null);
    try {
      const res = await simulatorApi.setSpeed(openSec, closeSec);
      setSimMsg(
        `Movement speed set: open ${res.open_duration_sec}s / close ${res.close_duration_sec}s`,
      );
    } catch (err) {
      setSimMsg(err instanceof Error ? err.message : "Speed update failed");
    }
  }

  async function inject(fault: string) {
    setSimMsg(null);
    try {
      if (gateId) {
        await api.injectFault(gateId, fault);
        setSimMsg(`Fault command ${fault} issued via API → MQTT`);
      } else {
        await simulatorApi.injectFault(fault);
        setSimMsg(`Fault ${fault} injected on simulator control API`);
      }
    } catch (err) {
      setSimMsg(err instanceof Error ? err.message : "Fault inject failed");
    }
  }

  async function clearFaults() {
    setSimMsg(null);
    try {
      if (gateId) {
        await api.issueCommand(gateId, "RESET_FAULT");
      }
      await simulatorApi.clearFaults();
      setSimMsg("Faults cleared");
    } catch (err) {
      setSimMsg(err instanceof Error ? err.message : "Clear failed");
    }
  }

  return (
    <div>
      <PageHeader
        title="Gate Simulator"
        description="Visualization and controls are driven by live backend gate/device state over WebSocket."
        actions={
          <div className="flex items-center gap-3">
            <span className="font-mono text-[11px] uppercase text-gateos-muted">
              WS {connected ? "live" : "offline"}
            </span>
            {gateList.length > 0 && (
              <select
                className="rounded-lg border border-gateos-border bg-gateos-panel px-3 py-2 text-sm text-white"
                value={gateId ?? ""}
                onChange={(e) => setGateId(e.target.value)}
              >
                {gateList.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.name}
                  </option>
                ))}
              </select>
            )}
          </div>
        }
      />

      {error && (
        <p className="mb-6 rounded-xl border border-rose-800 bg-rose-950/40 px-4 py-3 text-sm text-rose-200">
          {error}
        </p>
      )}

      {!gate ? (
        <p className="text-sm text-gateos-muted">No gate available to visualize.</p>
      ) : (
        <div className="grid gap-8 xl:grid-cols-[1.4fr_1fr]">
          <div className="space-y-4">
            <GateVisualizer
              state={state}
              positionPct={position}
              sensors={sensors}
              offline={offline}
            />
            <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-gateos-border bg-gateos-panel/50 px-4 py-3">
              <GateStateBadge state={offline ? "UNKNOWN" : state} />
              <span className="font-mono text-xs text-gateos-muted">
                Device {device?.external_id ?? "unlinked"} ·{" "}
                {device?.connection_status ?? "UNKNOWN"}
              </span>
              {state === "FAULT" && (
                <span className="rounded bg-rose-900/50 px-2 py-0.5 font-mono text-[10px] uppercase text-rose-200">
                  Fault active
                </span>
              )}
            </div>
          </div>

          <div className="space-y-6">
            <section className="rounded-2xl border border-gateos-border bg-gateos-panel/50 p-5">
              <h3 className="text-sm font-medium text-white">Commands</h3>
              <p className="mt-1 text-xs text-gateos-muted">
                REST → MQTT → simulator → telemetry → API → WebSocket
              </p>
              <div className="mt-4">
                <CommandBar gateId={gate.id} disabled={offline && !device} />
              </div>
            </section>

            <section className="rounded-2xl border border-gateos-border bg-gateos-panel/50 p-5">
              <h3 className="text-sm font-medium text-white">Fault injection</h3>
              <div className="mt-3 flex flex-wrap gap-2">
                {FAULTS.map((f) => (
                  <button
                    key={f}
                    type="button"
                    onClick={() => inject(f)}
                    className="rounded-lg border border-amber-800/60 bg-amber-950/30 px-3 py-1.5 font-mono text-[11px] uppercase text-amber-100 hover:bg-amber-900/40"
                  >
                    {f.replaceAll("_", " ")}
                  </button>
                ))}
                <button
                  type="button"
                  onClick={clearFaults}
                  className="rounded-lg border border-gateos-border bg-white/5 px-3 py-1.5 text-xs text-white"
                >
                  Clear faults
                </button>
              </div>
            </section>

            <section className="rounded-2xl border border-gateos-border bg-gateos-panel/50 p-5">
              <h3 className="text-sm font-medium text-white">Movement speed</h3>
              <p className="mt-1 text-xs text-gateos-muted">
                Configures the virtual controller open/close duration (simulator control API).
              </p>
              <div className="mt-3 grid grid-cols-2 gap-3">
                <label className="space-y-1 text-xs text-gateos-muted">
                  Open (sec)
                  <input
                    type="number"
                    min={0.5}
                    max={60}
                    step={0.5}
                    value={openSec}
                    onChange={(e) => setOpenSec(Number(e.target.value))}
                    className="w-full rounded-lg border border-gateos-border bg-[#0a1018] px-2 py-2 text-sm text-white"
                  />
                </label>
                <label className="space-y-1 text-xs text-gateos-muted">
                  Close (sec)
                  <input
                    type="number"
                    min={0.5}
                    max={60}
                    step={0.5}
                    value={closeSec}
                    onChange={(e) => setCloseSec(Number(e.target.value))}
                    className="w-full rounded-lg border border-gateos-border bg-[#0a1018] px-2 py-2 text-sm text-white"
                  />
                </label>
              </div>
              <button
                type="button"
                onClick={applySpeed}
                className="mt-3 rounded-lg bg-gateos-accent/90 px-3 py-2 text-xs font-medium text-[#041018]"
              >
                Apply speed
              </button>
            </section>

            {simMsg && (
              <p className="rounded-xl border border-gateos-border bg-black/20 px-3 py-2 font-mono text-xs text-gateos-muted">
                {simMsg}
              </p>
            )}
          </div>
        </div>
      )}

      <section className="mt-10">
        <h3 className="mb-3 text-lg font-medium text-white">Command history</h3>
        <div className="overflow-hidden rounded-2xl border border-gateos-border">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-gateos-border bg-black/20 font-mono text-[10px] uppercase text-gateos-muted">
              <tr>
                <th className="px-4 py-2 font-normal">Action</th>
                <th className="px-4 py-2 font-normal">Status</th>
                <th className="px-4 py-2 font-normal">Issued</th>
                <th className="px-4 py-2 font-normal">Message</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gateos-border bg-gateos-panel/40">
              {liveCommands.map((c) => (
                <tr key={c.id}>
                  <td className="px-4 py-2 font-mono text-xs text-white">{c.action}</td>
                  <td className="px-4 py-2 font-mono text-xs text-gateos-muted">{c.status}</td>
                  <td className="px-4 py-2 font-mono text-[11px] text-gateos-muted">
                    {new Date(c.issued_at).toLocaleTimeString()}
                  </td>
                  <td className="px-4 py-2 text-xs text-gateos-muted">{c.message || "—"}</td>
                </tr>
              ))}
              {liveCommands.length === 0 && (
                <tr>
                  <td colSpan={4} className="px-4 py-8 text-center text-gateos-muted">
                    No commands yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

export default function SimulatorPage() {
  return (
    <Suspense fallback={<div className="text-gateos-muted">Loading simulator…</div>}>
      <SimulatorInner />
    </Suspense>
  );
}
