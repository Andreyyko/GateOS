"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { PageHeader } from "@/components/PageHeader";
import { ConnectionBadge, GateStateBadge } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import { useRealtime } from "@/lib/realtime";
import type { Device, DeviceEvent, Gate } from "@/lib/types";

export default function OverviewPage() {
  const { gates, devices, upsertGates, upsertDevices, connected } = useRealtime();
  const [events, setEvents] = useState<DeviceEvent[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [g, d, e] = await Promise.all([
          api.gates(),
          api.devices(),
          api.events({ page_size: 8 }),
        ]);
        if (cancelled) return;
        upsertGates(g.items);
        upsertDevices(d.items);
        setEvents(e.items);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [upsertGates, upsertDevices]);

  const gateList = useMemo(() => Object.values(gates) as Gate[], [gates]);
  const deviceList = useMemo(() => Object.values(devices) as Device[], [devices]);

  const online = deviceList.filter((d) => d.connection_status === "ONLINE").length;
  const offline = deviceList.filter((d) => d.connection_status === "OFFLINE").length;
  const faults = gateList.filter((g) => g.reported_state === "FAULT").length;

  return (
    <div>
      <PageHeader
        title="Overview"
        description="Live inventory from the API and WebSocket hub — no client-side device fiction."
        actions={
          <span className="font-mono text-[11px] uppercase tracking-wide text-gateos-muted">
            Feed {connected ? "connected" : "reconnecting…"}
          </span>
        }
      />

      {error && (
        <p className="mb-6 rounded-xl border border-rose-800 bg-rose-950/40 px-4 py-3 text-sm text-rose-200">
          {error}
        </p>
      )}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Gates" value={loading ? "—" : String(gateList.length)} />
        <Stat label="Devices online" value={loading ? "—" : String(online)} accent="ok" />
        <Stat label="Devices offline" value={loading ? "—" : String(offline)} accent="danger" />
        <Stat label="Active faults" value={loading ? "—" : String(faults)} accent="warn" />
      </div>

      <section className="mt-10">
        <div className="mb-4 flex items-end justify-between">
          <h3 className="text-lg font-medium text-white">Gate statuses</h3>
          <Link href="/gates" className="text-sm text-gateos-accent hover:underline">
            View all
          </Link>
        </div>
        {gateList.length === 0 && !loading ? (
          <Empty text="No gates registered yet." />
        ) : (
          <div className="divide-y divide-gateos-border rounded-2xl border border-gateos-border bg-gateos-panel/60">
            {gateList.map((g) => (
              <Link
                key={g.id}
                href={`/simulator?gate=${g.id}`}
                className="flex items-center justify-between gap-4 px-4 py-3 transition hover:bg-white/[0.03]"
              >
                <div>
                  <p className="text-sm text-white">{g.name}</p>
                  <p className="font-mono text-[11px] text-gateos-muted">
                    {(g.position_pct ?? 0).toFixed(1)}% open
                  </p>
                </div>
                <GateStateBadge state={g.reported_state} />
              </Link>
            ))}
          </div>
        )}
      </section>

      <section className="mt-10 grid gap-8 lg:grid-cols-2">
        <div>
          <div className="mb-4 flex items-end justify-between">
            <h3 className="text-lg font-medium text-white">Devices</h3>
            <Link href="/devices" className="text-sm text-gateos-accent hover:underline">
              Devices
            </Link>
          </div>
          <div className="divide-y divide-gateos-border rounded-2xl border border-gateos-border bg-gateos-panel/60">
            {deviceList.map((d) => (
              <div key={d.id} className="flex items-center justify-between px-4 py-3">
                <div>
                  <p className="text-sm text-white">{d.name}</p>
                  <p className="font-mono text-[11px] text-gateos-muted">{d.external_id}</p>
                </div>
                <ConnectionBadge status={d.connection_status} />
              </div>
            ))}
            {deviceList.length === 0 && !loading && <Empty text="No devices." />}
          </div>
        </div>

        <div>
          <div className="mb-4 flex items-end justify-between">
            <h3 className="text-lg font-medium text-white">Recent events</h3>
            <Link href="/events" className="text-sm text-gateos-accent hover:underline">
              Event logs
            </Link>
          </div>
          <div className="divide-y divide-gateos-border rounded-2xl border border-gateos-border bg-gateos-panel/60">
            {events.map((e) => (
              <div key={e.id} className="px-4 py-3">
                <div className="flex items-center justify-between gap-3">
                  <p className="font-mono text-[11px] uppercase text-gateos-accent">
                    {e.event_type}
                  </p>
                  <p className="font-mono text-[10px] text-gateos-muted">
                    {new Date(e.occurred_at).toLocaleString()}
                  </p>
                </div>
                <p className="mt-1 text-sm text-gateos-muted">{e.message || "—"}</p>
              </div>
            ))}
            {events.length === 0 && !loading && <Empty text="No events yet." />}
          </div>
        </div>
      </section>

      <div className="mt-10 flex flex-wrap gap-3">
        <Link
          href="/simulator"
          className="rounded-xl bg-gateos-accent px-4 py-2.5 text-sm font-medium text-[#041018]"
        >
          Open gate simulator
        </Link>
        <Link
          href="/diagnostics"
          className="rounded-xl border border-gateos-border bg-white/5 px-4 py-2.5 text-sm text-white"
        >
          Diagnostics
        </Link>
      </div>
    </div>
  );
}

function Stat({
  label,
  value,
  accent,
}: {
  label: string;
  value: string;
  accent?: "ok" | "danger" | "warn";
}) {
  const color =
    accent === "ok"
      ? "text-emerald-300"
      : accent === "danger"
        ? "text-rose-300"
        : accent === "warn"
          ? "text-amber-300"
          : "text-white";
  return (
    <div className="rounded-2xl border border-gateos-border bg-gateos-panel/70 px-5 py-4">
      <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-gateos-muted">
        {label}
      </p>
      <p className={`mt-2 text-3xl font-semibold tabular-nums ${color}`}>{value}</p>
    </div>
  );
}

function Empty({ text }: { text: string }) {
  return <p className="px-4 py-8 text-center text-sm text-gateos-muted">{text}</p>;
}
