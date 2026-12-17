"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { PageHeader } from "@/components/PageHeader";
import { ConnectionBadge, GateStateBadge } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import { useRealtime } from "@/lib/realtime";
import type { Device, GateState } from "@/lib/types";

interface Diagnostics {
  device: Device;
  linked_gate_ids: string[];
  heartbeat_stale: boolean;
  effective_ui_state: GateState;
  notes: string[];
}

function DiagnosticsInner() {
  const search = useSearchParams();
  const preferred = search.get("device");
  const { devices, upsertDevices, connected } = useRealtime();
  const [deviceId, setDeviceId] = useState<string | null>(preferred);
  const [diag, setDiag] = useState<Diagnostics | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const page = await api.devices();
        if (cancelled) return;
        upsertDevices(page.items);
        setDeviceId(
          (prev) =>
            prev ??
            (preferred && page.items.some((d) => d.id === preferred)
              ? preferred
              : page.items[0]?.id ?? null),
        );
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [preferred, upsertDevices]);

  useEffect(() => {
    if (!deviceId) return;
    let cancelled = false;
    (async () => {
      try {
        const d = await api.diagnostics(deviceId);
        if (!cancelled) {
          setDiag(d as Diagnostics);
          upsertDevices([d.device]);
        }
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Diagnostics failed");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [deviceId, upsertDevices, connected]);

  const list = useMemo(
    () => (Object.values(devices) as Device[]).sort((a, b) => a.name.localeCompare(b.name)),
    [devices],
  );
  const live = deviceId ? devices[deviceId] : undefined;

  return (
    <div>
      <PageHeader
        title="Diagnostics"
        description="Effective UI state accounts for heartbeat freshness — offline devices cannot appear ONLINE."
        actions={
          <select
            className="rounded-lg border border-gateos-border bg-gateos-panel px-3 py-2 text-sm text-white"
            value={deviceId ?? ""}
            onChange={(e) => setDeviceId(e.target.value)}
          >
            {list.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
        }
      />

      {error && (
        <p className="mb-6 rounded-xl border border-rose-800 bg-rose-950/40 px-4 py-3 text-sm text-rose-200">
          {error}
        </p>
      )}

      {!diag || !live ? (
        <p className="text-sm text-gateos-muted">Select a device to inspect.</p>
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-2xl border border-gateos-border bg-gateos-panel/50 p-5">
            <h3 className="text-lg text-white">{live.name}</h3>
            <p className="mt-1 font-mono text-xs text-gateos-muted">{live.external_id}</p>
            <div className="mt-4 flex flex-wrap gap-2">
              <ConnectionBadge status={live.connection_status} />
              <GateStateBadge state={diag.effective_ui_state} />
              {diag.heartbeat_stale && (
                <span className="rounded bg-amber-900/50 px-2 py-0.5 font-mono text-[10px] uppercase text-amber-100">
                  Heartbeat stale
                </span>
              )}
            </div>
            <dl className="mt-6 space-y-3 text-sm">
              <Row
                label="Last heartbeat"
                value={
                  live.last_heartbeat_at
                    ? new Date(live.last_heartbeat_at).toLocaleString()
                    : "never"
                }
              />
              <Row
                label="Last communication"
                value={
                  live.last_communication_at
                    ? new Date(live.last_communication_at).toLocaleString()
                    : "never"
                }
              />
              <Row label="Last error" value={live.last_error || "none"} />
              <Row
                label="Linked gates"
                value={
                  diag.linked_gate_ids.length
                    ? diag.linked_gate_ids.join(", ")
                    : "none"
                }
              />
            </dl>
          </div>

          <div className="space-y-4">
            <div className="rounded-2xl border border-gateos-border bg-gateos-panel/50 p-5">
              <h3 className="text-sm font-medium text-white">Notes</h3>
              <ul className="mt-3 space-y-2">
                {diag.notes.map((n) => (
                  <li
                    key={n}
                    className="rounded-lg border border-gateos-border/80 bg-black/20 px-3 py-2 text-sm text-gateos-muted"
                  >
                    {n}
                  </li>
                ))}
                {diag.notes.length === 0 && (
                  <li className="text-sm text-gateos-muted">No diagnostic notes.</li>
                )}
              </ul>
            </div>
            <div className="rounded-2xl border border-gateos-border bg-gateos-panel/50 p-5">
              <h3 className="text-sm font-medium text-white">Live telemetry snapshot</h3>
              <pre className="mt-3 max-h-80 overflow-auto rounded-xl bg-black/30 p-3 font-mono text-[11px] text-gateos-muted">
                {live.last_telemetry
                  ? JSON.stringify(live.last_telemetry, null, 2)
                  : "No telemetry."}
              </pre>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4 border-b border-gateos-border/60 pb-2">
      <dt className="text-gateos-muted">{label}</dt>
      <dd className="text-right font-mono text-xs text-white">{value}</dd>
    </div>
  );
}

export default function DiagnosticsPage() {
  return (
    <Suspense fallback={<div className="text-gateos-muted">Loading…</div>}>
      <DiagnosticsInner />
    </Suspense>
  );
}
