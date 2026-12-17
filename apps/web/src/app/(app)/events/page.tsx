"use client";

import { useEffect, useState } from "react";
import { PageHeader } from "@/components/PageHeader";
import { GateStateBadge } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import { useRealtime } from "@/lib/realtime";
import type { DeviceEvent, Gate } from "@/lib/types";

export default function EventsPage() {
  const { gates, lastEvent, upsertGates } = useRealtime();
  const [events, setEvents] = useState<DeviceEvent[]>([]);
  const [gateFilter, setGateFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.gates().then((g) => upsertGates(g.items)).catch(() => undefined);
  }, [upsertGates]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      try {
        const page = await api.events({
          gate_id: gateFilter || undefined,
          page_size: 100,
        });
        if (!cancelled) setEvents(page.items);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load events");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [gateFilter, lastEvent?.event === "event.created" ? lastEvent : null]);

  const gateList = Object.values(gates) as Gate[];
  const filtered = events.filter((e) => {
    if (typeFilter && !e.event_type.toLowerCase().includes(typeFilter.toLowerCase())) {
      return false;
    }
    if (severityFilter && e.severity.toUpperCase() !== severityFilter.toUpperCase()) {
      return false;
    }
    return true;
  });

  return (
    <div>
      <PageHeader
        title="Event Logs"
        description="Device and command events persisted by the API. Live refreshes when new events arrive."
      />

      <div className="mb-6 flex flex-wrap gap-3">
        <select
          className="rounded-lg border border-gateos-border bg-gateos-panel px-3 py-2 text-sm text-white"
          value={gateFilter}
          onChange={(e) => setGateFilter(e.target.value)}
        >
          <option value="">All gates</option>
          {gateList.map((g) => (
            <option key={g.id} value={g.id}>
              {g.name}
            </option>
          ))}
        </select>
        <input
          placeholder="Filter event type…"
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="min-w-[200px] flex-1 rounded-lg border border-gateos-border bg-gateos-panel px-3 py-2 text-sm text-white outline-none focus:border-gateos-accent"
        />
        <select
          className="rounded-lg border border-gateos-border bg-gateos-panel px-3 py-2 text-sm text-white"
          value={severityFilter}
          onChange={(e) => setSeverityFilter(e.target.value)}
        >
          <option value="">All severities</option>
          <option value="DEBUG">DEBUG</option>
          <option value="INFO">INFO</option>
          <option value="WARNING">WARNING</option>
          <option value="ERROR">ERROR</option>
          <option value="CRITICAL">CRITICAL</option>
        </select>
      </div>

      {error && (
        <p className="mb-6 rounded-xl border border-rose-800 bg-rose-950/40 px-4 py-3 text-sm text-rose-200">
          {error}
        </p>
      )}

      <div className="overflow-hidden rounded-2xl border border-gateos-border">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-gateos-border bg-black/20 font-mono text-[10px] uppercase text-gateos-muted">
            <tr>
              <th className="px-4 py-3 font-normal">Time</th>
              <th className="px-4 py-3 font-normal">Type</th>
              <th className="px-4 py-3 font-normal">Severity</th>
              <th className="px-4 py-3 font-normal">Gate state</th>
              <th className="px-4 py-3 font-normal">Message</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gateos-border bg-gateos-panel/40">
            {filtered.map((e) => (
              <tr key={e.id}>
                <td className="whitespace-nowrap px-4 py-2.5 font-mono text-[11px] text-gateos-muted">
                  {new Date(e.occurred_at).toLocaleString()}
                </td>
                <td className="px-4 py-2.5 font-mono text-xs text-gateos-accent">
                  {e.event_type}
                </td>
                <td className="px-4 py-2.5 font-mono text-xs uppercase text-gateos-muted">
                  {e.severity}
                </td>
                <td className="px-4 py-2.5">
                  {e.gate_state ? <GateStateBadge state={e.gate_state} /> : "—"}
                </td>
                <td className="px-4 py-2.5 text-gateos-muted">{e.message || "—"}</td>
              </tr>
            ))}
            {!loading && filtered.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-10 text-center text-gateos-muted">
                  No events match.
                </td>
              </tr>
            )}
            {loading && (
              <tr>
                <td colSpan={5} className="px-4 py-10 text-center text-gateos-muted">
                  Loading…
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
