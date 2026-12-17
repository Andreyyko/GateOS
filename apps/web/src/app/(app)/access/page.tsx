"use client";

import { FormEvent, useEffect, useState } from "react";
import { PageHeader } from "@/components/PageHeader";
import { api, ApiError } from "@/lib/api";
import type { AccessAttempt, AccessCode, Gate } from "@/lib/types";

export default function AccessPage() {
  const [codes, setCodes] = useState<AccessCode[]>([]);
  const [attempts, setAttempts] = useState<AccessAttempt[]>([]);
  const [gates, setGates] = useState<Gate[]>([]);
  const [label, setLabel] = useState("Temporary guest");
  const [pin, setPin] = useState("246810");
  const [gateId, setGateId] = useState("");
  const [oneTime, setOneTime] = useState(true);
  const [expiresHours, setExpiresHours] = useState(24);
  const [createdPin, setCreatedPin] = useState<string | null>(null);
  const [redeemPin, setRedeemPin] = useState("");
  const [redeemGate, setRedeemGate] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    const [c, a, g] = await Promise.all([
      api.accessCodes({ include_revoked: true }),
      api.accessAttempts(),
      api.gates(),
    ]);
    setCodes(c.items);
    setAttempts(a.items);
    setGates(g.items);
    if (!gateId && g.items[0]) setGateId(g.items[0].id);
    if (!redeemGate && g.items[0]) setRedeemGate(g.items[0].id);
  }

  useEffect(() => {
    refresh().catch((err) =>
      setError(err instanceof Error ? err.message : "Failed to load access data"),
    );
  }, []);

  async function onCreate(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setMessage(null);
    setCreatedPin(null);
    try {
      const expires_at = new Date(Date.now() + expiresHours * 3600_000).toISOString();
      const res = await api.createAccessCode({
        label,
        pin,
        gate_id: gateId || null,
        one_time: oneTime,
        expires_at,
        issue_open_on_redeem: true,
      });
      setCreatedPin(res.pin);
      setMessage(`Created “${res.code.label}”. Copy the PIN now — it is not stored.`);
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Create failed");
    }
  }

  async function onRevoke(id: string) {
    setError(null);
    try {
      await api.revokeAccessCode(id);
      setMessage("Access code revoked");
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Revoke failed");
    }
  }

  async function onRedeem(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setMessage(null);
    try {
      const res = await api.redeemAccessCode({
        pin: redeemPin,
        gate_id: redeemGate || null,
      });
      setMessage(
        res.success
          ? `Redeemed: ${res.reason}${res.command_id ? ` · command ${res.command_id}` : ""}`
          : `Denied: ${res.reason}`,
      );
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Redeem failed");
    }
  }

  return (
    <div>
      <PageHeader
        title="Access Control"
        description="Temporary PIN codes are hashed at rest. Plaintext is shown once on create."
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
          <h3 className="text-sm font-medium text-white">Create access code</h3>
          <label className="block space-y-1 text-xs text-gateos-muted">
            Label
            <input
              className="w-full rounded-lg border border-gateos-border bg-[#0a1018] px-3 py-2 text-sm text-white"
              value={label}
              onChange={(e) => setLabel(e.target.value)}
              required
            />
          </label>
          <label className="block space-y-1 text-xs text-gateos-muted">
            PIN (4–12 digits)
            <input
              className="w-full rounded-lg border border-gateos-border bg-[#0a1018] px-3 py-2 font-mono text-sm text-white"
              value={pin}
              onChange={(e) => setPin(e.target.value)}
              pattern="[0-9]{4,12}"
              required
            />
          </label>
          <label className="block space-y-1 text-xs text-gateos-muted">
            Gate scope
            <select
              className="w-full rounded-lg border border-gateos-border bg-[#0a1018] px-3 py-2 text-sm text-white"
              value={gateId}
              onChange={(e) => setGateId(e.target.value)}
            >
              <option value="">Any gate in org</option>
              {gates.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name}
                </option>
              ))}
            </select>
          </label>
          <label className="block space-y-1 text-xs text-gateos-muted">
            Expires in (hours)
            <input
              type="number"
              min={1}
              max={720}
              className="w-full rounded-lg border border-gateos-border bg-[#0a1018] px-3 py-2 text-sm text-white"
              value={expiresHours}
              onChange={(e) => setExpiresHours(Number(e.target.value))}
            />
          </label>
          <label className="flex items-center gap-2 text-sm text-gateos-muted">
            <input
              type="checkbox"
              checked={oneTime}
              onChange={(e) => setOneTime(e.target.checked)}
            />
            One-time use
          </label>
          <button
            type="submit"
            className="rounded-xl bg-gateos-accent px-4 py-2.5 text-sm font-medium text-[#041018]"
          >
            Create code
          </button>
          {createdPin && (
            <p className="rounded-lg border border-emerald-800 bg-emerald-950/30 px-3 py-2 font-mono text-sm text-emerald-100">
              PIN (copy now): {createdPin}
            </p>
          )}
        </form>

        <form
          onSubmit={onRedeem}
          className="space-y-4 rounded-2xl border border-gateos-border bg-gateos-panel/50 p-5"
        >
          <h3 className="text-sm font-medium text-white">Redeem PIN</h3>
          <p className="text-xs text-gateos-muted">
            Successful redeem can issue OPEN through the normal API → MQTT path.
          </p>
          <label className="block space-y-1 text-xs text-gateos-muted">
            PIN
            <input
              className="w-full rounded-lg border border-gateos-border bg-[#0a1018] px-3 py-2 font-mono text-sm text-white"
              value={redeemPin}
              onChange={(e) => setRedeemPin(e.target.value)}
              required
            />
          </label>
          <label className="block space-y-1 text-xs text-gateos-muted">
            Gate
            <select
              className="w-full rounded-lg border border-gateos-border bg-[#0a1018] px-3 py-2 text-sm text-white"
              value={redeemGate}
              onChange={(e) => setRedeemGate(e.target.value)}
            >
              {gates.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name}
                </option>
              ))}
            </select>
          </label>
          <button
            type="submit"
            className="rounded-xl border border-gateos-border bg-white/5 px-4 py-2.5 text-sm text-white"
          >
            Redeem
          </button>
        </form>
      </div>

      <section className="mt-10">
        <h3 className="mb-3 text-lg font-medium text-white">Codes</h3>
        <div className="overflow-hidden rounded-2xl border border-gateos-border">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-gateos-border bg-black/20 font-mono text-[10px] uppercase text-gateos-muted">
              <tr>
                <th className="px-4 py-3 font-normal">Label</th>
                <th className="px-4 py-3 font-normal">Uses</th>
                <th className="px-4 py-3 font-normal">Expires</th>
                <th className="px-4 py-3 font-normal">Status</th>
                <th className="px-4 py-3 font-normal" />
              </tr>
            </thead>
            <tbody className="divide-y divide-gateos-border bg-gateos-panel/40">
              {codes.map((c) => (
                <tr key={c.id}>
                  <td className="px-4 py-3 text-white">
                    {c.label}
                    {c.one_time && (
                      <span className="ml-2 font-mono text-[10px] uppercase text-gateos-accent">
                        one-time
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-gateos-muted">
                    {c.use_count}
                    {c.max_uses != null ? ` / ${c.max_uses}` : ""}
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-gateos-muted">
                    {c.expires_at ? new Date(c.expires_at).toLocaleString() : "—"}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-gateos-muted">
                    {c.is_revoked ? "revoked" : "active"}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {!c.is_revoked && (
                      <button
                        type="button"
                        onClick={() => onRevoke(c.id)}
                        className="text-xs text-rose-300 hover:underline"
                      >
                        Revoke
                      </button>
                    )}
                  </td>
                </tr>
              ))}
              {codes.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-gateos-muted">
                    No access codes yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <section className="mt-10">
        <h3 className="mb-3 text-lg font-medium text-white">Access history</h3>
        <div className="overflow-hidden rounded-2xl border border-gateos-border">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-gateos-border bg-black/20 font-mono text-[10px] uppercase text-gateos-muted">
              <tr>
                <th className="px-4 py-3 font-normal">Time</th>
                <th className="px-4 py-3 font-normal">Result</th>
                <th className="px-4 py-3 font-normal">Reason</th>
                <th className="px-4 py-3 font-normal">IP</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gateos-border bg-gateos-panel/40">
              {attempts.map((a) => (
                <tr key={a.id}>
                  <td className="px-4 py-2.5 font-mono text-[11px] text-gateos-muted">
                    {new Date(a.attempted_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-xs">
                    {a.success ? (
                      <span className="text-emerald-300">success</span>
                    ) : (
                      <span className="text-rose-300">denied</span>
                    )}
                  </td>
                  <td className="px-4 py-2.5 text-gateos-muted">{a.reason || "—"}</td>
                  <td className="px-4 py-2.5 font-mono text-[11px] text-gateos-muted">
                    {a.ip_address || "—"}
                  </td>
                </tr>
              ))}
              {attempts.length === 0 && (
                <tr>
                  <td colSpan={4} className="px-4 py-8 text-center text-gateos-muted">
                    No attempts yet.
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
