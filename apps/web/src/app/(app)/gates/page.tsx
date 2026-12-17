"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { PageHeader } from "@/components/PageHeader";
import { GateStateBadge } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import { useRealtime } from "@/lib/realtime";
import type { Gate, Site } from "@/lib/types";

export default function GatesPage() {
  const { gates, upsertGates } = useRealtime();
  const [sites, setSites] = useState<Record<string, Site>>({});
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [g, s] = await Promise.all([api.gates(), api.sites()]);
        if (cancelled) return;
        upsertGates(g.items);
        const map: Record<string, Site> = {};
        for (const site of s.items) map[site.id] = site;
        setSites(map);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load gates");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [upsertGates]);

  const list = useMemo(
    () => (Object.values(gates) as Gate[]).sort((a, b) => a.name.localeCompare(b.name)),
    [gates],
  );

  return (
    <div>
      <PageHeader
        title="Gates"
        description="Reported state and position come from MQTT telemetry via the API."
      />
      {error && (
        <p className="mb-6 rounded-xl border border-rose-800 bg-rose-950/40 px-4 py-3 text-sm text-rose-200">
          {error}
        </p>
      )}
      <div className="overflow-hidden rounded-2xl border border-gateos-border">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-gateos-border bg-black/20 font-mono text-[10px] uppercase tracking-wide text-gateos-muted">
            <tr>
              <th className="px-4 py-3 font-normal">Name</th>
              <th className="px-4 py-3 font-normal">Site</th>
              <th className="px-4 py-3 font-normal">State</th>
              <th className="px-4 py-3 font-normal">Position</th>
              <th className="px-4 py-3 font-normal" />
            </tr>
          </thead>
          <tbody className="divide-y divide-gateos-border bg-gateos-panel/40">
            {list.map((g) => (
              <tr key={g.id} className="hover:bg-white/[0.02]">
                <td className="px-4 py-3 text-white">{g.name}</td>
                <td className="px-4 py-3 text-gateos-muted">
                  {sites[g.site_id]?.name ?? "—"}
                </td>
                <td className="px-4 py-3">
                  <GateStateBadge state={g.reported_state} />
                </td>
                <td className="px-4 py-3 font-mono text-gateos-muted">
                  {(g.position_pct ?? 0).toFixed(1)}%
                </td>
                <td className="px-4 py-3 text-right">
                  <Link
                    href={`/simulator?gate=${g.id}`}
                    className="text-gateos-accent hover:underline"
                  >
                    Control
                  </Link>
                </td>
              </tr>
            ))}
            {list.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-10 text-center text-gateos-muted">
                  No gates found.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
