"use client";

import { FormEvent, useEffect, useState } from "react";
import { PageHeader } from "@/components/PageHeader";
import { api, ApiError } from "@/lib/api";
import type { Automation, AutomationExecution, Gate } from "@/lib/types";

export default function AutomationsPage() {
  const [items, setItems] = useState<Automation[]>([]);
  const [executions, setExecutions] = useState<AutomationExecution[]>([]);
  const [gates, setGates] = useState<Gate[]>([]);
  const [gateId, setGateId] = useState("");
  const [delaySec, setDelaySec] = useState(45);
  const [name, setName] = useState("Auto-close when open too long");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    const [a, e, g] = await Promise.all([
      api.automations(),
      api.automationExecutions(),
      api.gates(),
    ]);
    setItems(a.items);
    setExecutions(e.items);
    setGates(g.items);
    if (!gateId && g.items[0]) setGateId(g.items[0].id);
  }

  useEffect(() => {
    refresh().catch((err) =>
      setError(err instanceof Error ? err.message : "Failed to load automations"),
    );
  }, []);

  async function onCreate(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setMessage(null);
    if (!gateId) {
      setError("Select a gate");
      return;
    }
    try {
      await api.createAutomation({
        name,
        description:
          "Closes only when open duration exceeded and safety sensors are explicitly clear.",
        enabled: true,
        conditions: {
          all: [
            { type: "gate_state", gate_id: gateId, equals: "OPEN" },
            { type: "open_duration_sec", gate_id: gateId, gte: delaySec },
            { type: "sensors_clear_for_close", gate_id: gateId },
          ],
        },
        actions: [
          { type: "issue_command", gate_id: gateId, action: "CLOSE" },
          {
            type: "record_event",
            event_type: "AUTO_CLOSE_TRIGGERED",
            severity: "INFO",
            message: "Automation requested CLOSE after open delay",
            gate_id: gateId,
          },
        ],
      });
      setMessage("Automation created");
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Create failed");
    }
  }

  async function toggle(id: string, enabled: boolean) {
    try {
      await api.updateAutomation(id, { enabled: !enabled });
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Update failed");
    }
  }

  async function remove(id: string) {
    try {
      await api.deleteAutomation(id);
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Delete failed");
    }
  }

  async function createOfflineNotify() {
    setError(null);
    try {
      const devices = await api.devices();
      const device = devices.items[0];
      if (!device) {
        setError("No device to watch");
        return;
      }
      await api.createAutomation({
        name: "Notify device offline",
        enabled: true,
        conditions: {
          all: [
            {
              type: "device_connection",
              device_id: device.id,
              equals: "OFFLINE",
            },
          ],
        },
        actions: [
          {
            type: "record_event",
            event_type: "DEVICE_OFFLINE_ALERT",
            severity: "WARNING",
            message: `Device ${device.external_id} went offline`,
            device_id: device.id,
          },
        ],
      });
      setMessage("Offline notify automation created");
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Create failed");
    }
  }

  return (
    <div>
      <PageHeader
        title="Automations"
        description="Allowlisted conditions and actions only — no user scripts. Auto-close rechecks sensor freshness before CLOSE."
      />

      {(error || message) && (
        <p
          className={`mb-6 rounded-xl border px-4 py-3 text-sm ${
            error
              ? "border-rose-800 bg-rose-950/40 text-rose-200"
              : "border-gateos-border bg-black/20 text-gateos-muted"
          }`}
        >
          {error || message}
        </p>
      )}

      <div className="grid gap-8 xl:grid-cols-2">
        <form
          onSubmit={onCreate}
          className="space-y-4 rounded-2xl border border-gateos-border bg-gateos-panel/50 p-5"
        >
          <h3 className="text-sm font-medium text-white">Create auto-close rule</h3>
          <label className="block space-y-1 text-xs text-gateos-muted">
            Name
            <input
              className="w-full rounded-lg border border-gateos-border bg-[#0a1018] px-3 py-2 text-sm text-white"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
          </label>
          <label className="block space-y-1 text-xs text-gateos-muted">
            Gate
            <select
              className="w-full rounded-lg border border-gateos-border bg-[#0a1018] px-3 py-2 text-sm text-white"
              value={gateId}
              onChange={(e) => setGateId(e.target.value)}
            >
              {gates.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name}
                </option>
              ))}
            </select>
          </label>
          <label className="block space-y-1 text-xs text-gateos-muted">
            Open duration before close (sec)
            <input
              type="number"
              min={5}
              max={3600}
              className="w-full rounded-lg border border-gateos-border bg-[#0a1018] px-3 py-2 text-sm text-white"
              value={delaySec}
              onChange={(e) => setDelaySec(Number(e.target.value))}
            />
          </label>
          <button
            type="submit"
            className="rounded-xl bg-gateos-accent px-4 py-2.5 text-sm font-medium text-[#041018]"
          >
            Create automation
          </button>
          <button
            type="button"
            onClick={createOfflineNotify}
            className="ml-2 rounded-xl border border-gateos-border bg-white/5 px-4 py-2.5 text-sm text-white"
          >
            Add offline notify
          </button>
        </form>

        <div className="rounded-2xl border border-dashed border-gateos-border bg-gateos-panel/30 p-5 text-sm text-gateos-muted">
          <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-gateos-accent">
            Safety
          </p>
          <ul className="mt-3 list-disc space-y-2 pl-5">
            <li>CLOSE requires ONLINE heartbeat + fresh telemetry.</li>
            <li>
              `power_ok`, `obstruction`, and `photoelectric` must be present — missing sensors
              block close.
            </li>
            <li>Network loss never triggers movement.</li>
            <li>STOP remains available via normal command path and preempts movement.</li>
          </ul>
        </div>
      </div>

      <section className="mt-10">
        <h3 className="mb-3 text-lg font-medium text-white">Rules</h3>
        <div className="divide-y divide-gateos-border overflow-hidden rounded-2xl border border-gateos-border bg-gateos-panel/40">
          {items.map((a) => (
            <div key={a.id} className="flex flex-wrap items-start justify-between gap-4 px-4 py-4">
              <div>
                <p className="text-white">{a.name}</p>
                <p className="mt-1 text-xs text-gateos-muted">{a.description || "—"}</p>
                <p className="mt-2 font-mono text-[10px] uppercase text-gateos-muted">
                  {a.enabled ? "enabled" : "disabled"} · {a.actions.length} actions
                </p>
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => toggle(a.id, a.enabled)}
                  className="rounded-lg border border-gateos-border px-3 py-1.5 text-xs text-white"
                >
                  {a.enabled ? "Disable" : "Enable"}
                </button>
                <button
                  type="button"
                  onClick={() => remove(a.id)}
                  className="rounded-lg border border-rose-900/50 px-3 py-1.5 text-xs text-rose-200"
                >
                  Delete
                </button>
              </div>
            </div>
          ))}
          {items.length === 0 && (
            <p className="px-4 py-8 text-center text-sm text-gateos-muted">No automations yet.</p>
          )}
        </div>
      </section>

      <section className="mt-10">
        <h3 className="mb-3 text-lg font-medium text-white">Execution history</h3>
        <div className="overflow-hidden rounded-2xl border border-gateos-border">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-gateos-border bg-black/20 font-mono text-[10px] uppercase text-gateos-muted">
              <tr>
                <th className="px-4 py-3 font-normal">Time</th>
                <th className="px-4 py-3 font-normal">Trigger</th>
                <th className="px-4 py-3 font-normal">Result</th>
                <th className="px-4 py-3 font-normal">Error</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gateos-border bg-gateos-panel/40">
              {executions.map((ex) => (
                <tr key={ex.id}>
                  <td className="px-4 py-2.5 font-mono text-[11px] text-gateos-muted">
                    {new Date(ex.executed_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-xs text-gateos-accent">
                    {ex.trigger_event || "—"}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-xs">
                    {ex.success ? (
                      <span className="text-emerald-300">ok</span>
                    ) : (
                      <span className="text-rose-300">failed</span>
                    )}
                  </td>
                  <td className="px-4 py-2.5 text-xs text-gateos-muted">
                    {ex.error_message || "—"}
                  </td>
                </tr>
              ))}
              {executions.length === 0 && (
                <tr>
                  <td colSpan={4} className="px-4 py-8 text-center text-gateos-muted">
                    No executions yet.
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
