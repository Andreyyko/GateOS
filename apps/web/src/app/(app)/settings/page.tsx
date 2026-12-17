"use client";

import { useEffect, useState } from "react";
import { PageHeader } from "@/components/PageHeader";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useRealtime } from "@/lib/realtime";

export default function SettingsPage() {
  const { user, organizations, orgId, setOrgId } = useAuth();
  const { connected } = useRealtime();
  const [health, setHealth] = useState<{ status: string; phase: number } | null>(null);
  const [ready, setReady] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth(null));
    fetch(`${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"}/ready`)
      .then((r) => r.json())
      .then(setReady)
      .catch(() => setReady(null));
  }, []);

  return (
    <div>
      <PageHeader
        title="Settings"
        description="Session, organization context, and backend readiness."
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-2xl border border-gateos-border bg-gateos-panel/50 p-5">
          <h3 className="text-sm font-medium text-white">Account</h3>
          <dl className="mt-4 space-y-3 text-sm">
            <div className="flex justify-between gap-4">
              <dt className="text-gateos-muted">Name</dt>
              <dd className="text-white">{user?.full_name}</dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-gateos-muted">Email</dt>
              <dd className="font-mono text-xs text-white">{user?.email}</dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-gateos-muted">Organization</dt>
              <dd>
                <select
                  className="rounded-lg border border-gateos-border bg-[#0a1018] px-2 py-1 text-sm text-white"
                  value={orgId ?? ""}
                  onChange={(e) => setOrgId(e.target.value)}
                >
                  {organizations.map((o) => (
                    <option key={o.id} value={o.id}>
                      {o.name}
                    </option>
                  ))}
                </select>
              </dd>
            </div>
          </dl>
        </section>

        <section className="rounded-2xl border border-gateos-border bg-gateos-panel/50 p-5">
          <h3 className="text-sm font-medium text-white">Connectivity</h3>
          <dl className="mt-4 space-y-3 text-sm">
            <div className="flex justify-between gap-4">
              <dt className="text-gateos-muted">WebSocket</dt>
              <dd className="font-mono text-xs text-white">
                {connected ? "connected" : "disconnected"}
              </dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-gateos-muted">API health</dt>
              <dd className="font-mono text-xs text-white">
                {health ? `${health.status} · phase ${health.phase}` : "unreachable"}
              </dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-gateos-muted">API ready</dt>
              <dd className="font-mono text-xs text-white">
                {ready ? String(ready.status) : "unreachable"}
              </dd>
            </div>
          </dl>
          {ready && (
            <pre className="mt-4 overflow-auto rounded-xl bg-black/30 p-3 font-mono text-[11px] text-gateos-muted">
              {JSON.stringify(ready, null, 2)}
            </pre>
          )}
        </section>
      </div>
    </div>
  );
}
