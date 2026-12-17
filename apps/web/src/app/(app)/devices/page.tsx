"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { PageHeader } from "@/components/PageHeader";
import { ConnectionBadge, GateStateBadge } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import { useRealtime } from "@/lib/realtime";
import type { Device } from "@/lib/types";

export default function DevicesPage() {
  const { devices, upsertDevices } = useRealtime();
  const [selected, setSelected] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const page = await api.devices();
        if (cancelled) return;
        upsertDevices(page.items);
        setSelected((prev) => prev ?? page.items[0]?.id ?? null);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [upsertDevices]);

  const list = useMemo(
    () => (Object.values(devices) as Device[]).sort((a, b) => a.name.localeCompare(b.name)),
    [devices],
  );
  const device = selected ? devices[selected] : undefined;
  const telemetry = device?.last_telemetry;

  return (
    <div>
      <PageHeader
        title="Devices"
        description="Connection and telemetry reported by controllers through MQTT."
      />
      {error && (
        <p className="mb-6 rounded-xl border border-rose-800 bg-rose-950/40 px-4 py-3 text-sm text-rose-200">
          {error}
        </p>
      )}

      <div className="grid gap-6 lg:grid-cols-[320px_1fr]">
        <div className="divide-y divide-gateos-border overflow-hidden rounded-2xl border border-gateos-border bg-gateos-panel/50">
          {list.map((d) => (
            <button
              key={d.id}
              type="button"
              onClick={() => setSelected(d.id)}
              className={`block w-full px-4 py-3 text-left transition ${
                selected === d.id ? "bg-white/10" : "hover:bg-white/[0.03]"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <p className="text-sm text-white">{d.name}</p>
                <ConnectionBadge status={d.connection_status} />
              </div>
              <p className="mt-1 font-mono text-[11px] text-gateos-muted">{d.external_id}</p>
            </button>
          ))}
          {list.length === 0 && (
            <p className="px-4 py-8 text-center text-sm text-gateos-muted">No devices.</p>
          )}
        </div>

        {device ? (
          <div className="space-y-4 rounded-2xl border border-gateos-border bg-gateos-panel/40 p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h3 className="text-xl text-white">{device.name}</h3>
                <p className="mt-1 font-mono text-xs text-gateos-muted">{device.external_id}</p>
              </div>
              <Link
                href={`/diagnostics?device=${device.id}`}
                className="text-sm text-gateos-accent hover:underline"
              >
                Open diagnostics
              </Link>
            </div>

            <dl className="grid gap-3 sm:grid-cols-2">
              <Field label="Type" value={device.device_type} />
              <Field label="Model" value={device.hardware_model || "—"} />
              <Field label="Firmware" value={device.firmware_version || "—"} />
              <Field label="IP" value={device.ip_address || "—"} />
              <Field
                label="Last heartbeat"
                value={
                  device.last_heartbeat_at
                    ? new Date(device.last_heartbeat_at).toLocaleString()
                    : "—"
                }
              />
              <Field
                label="Last communication"
                value={
                  device.last_communication_at
                    ? new Date(device.last_communication_at).toLocaleString()
                    : "—"
                }
              />
              <div>
                <dt className="font-mono text-[10px] uppercase text-gateos-muted">State</dt>
                <dd className="mt-1">
                  <GateStateBadge state={device.reported_state} />
                </dd>
              </div>
              <Field label="Last error" value={device.last_error || "none"} />
            </dl>

            <div>
              <p className="font-mono text-[10px] uppercase text-gateos-muted">Capabilities</p>
              <div className="mt-2 flex flex-wrap gap-2">
                {(device.capabilities || []).map((c) => (
                  <span
                    key={c}
                    className="rounded border border-gateos-border px-2 py-0.5 font-mono text-[10px] text-gateos-muted"
                  >
                    {c}
                  </span>
                ))}
              </div>
            </div>

            <div>
              <p className="font-mono text-[10px] uppercase text-gateos-muted">
                Last telemetry
              </p>
              <pre className="mt-2 max-h-72 overflow-auto rounded-xl border border-gateos-border bg-black/30 p-3 font-mono text-[11px] text-gateos-muted">
                {telemetry ? JSON.stringify(telemetry, null, 2) : "No telemetry received yet."}
              </pre>
            </div>
          </div>
        ) : (
          <p className="text-sm text-gateos-muted">Select a device.</p>
        )}
      </div>
    </div>
  );
}

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="font-mono text-[10px] uppercase text-gateos-muted">{label}</dt>
      <dd className="mt-1 text-sm text-white">{value}</dd>
    </div>
  );
}
