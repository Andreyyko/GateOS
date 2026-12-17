"use client";

import { useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { CommandAction } from "@/lib/types";

const ACTIONS: { action: CommandAction; label: string; className: string }[] = [
  {
    action: "OPEN",
    label: "Open",
    className: "bg-emerald-600/90 hover:bg-emerald-500 text-white",
  },
  {
    action: "CLOSE",
    label: "Close",
    className: "bg-amber-600/90 hover:bg-amber-500 text-white",
  },
  {
    action: "STOP",
    label: "Stop",
    className: "bg-rose-700/90 hover:bg-rose-600 text-white",
  },
  {
    action: "RESET_FAULT",
    label: "Reset fault",
    className: "border border-gateos-border bg-white/5 hover:bg-white/10 text-white",
  },
];

export function CommandBar({
  gateId,
  disabled,
}: {
  gateId: string;
  disabled?: boolean;
}) {
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function run(action: CommandAction) {
    setBusy(action);
    setError(null);
    setMessage(null);
    try {
      const cmd = await api.issueCommand(gateId, action);
      // Never claim success from the HTTP accept alone — status is PENDING until device confirms.
      setMessage(
        cmd.status === "PENDING" || cmd.status === "ACCEPTED" || cmd.status === "EXECUTING"
          ? `${cmd.action} issued (${cmd.status}) — waiting for device confirmation`
          : `${cmd.action} → ${cmd.status}`,
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Command failed");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2">
        {ACTIONS.map((a) => (
          <button
            key={a.action}
            type="button"
            disabled={disabled || busy !== null}
            onClick={() => run(a.action)}
            className={`rounded-xl px-4 py-2 text-sm font-medium transition disabled:opacity-50 ${a.className}`}
          >
            {busy === a.action ? "…" : a.label}
          </button>
        ))}
      </div>
      {message && (
        <p className="font-mono text-xs text-gateos-muted">{message}</p>
      )}
      {error && (
        <p className="rounded-lg border border-rose-800 bg-rose-950/40 px-3 py-2 text-sm text-rose-200">
          {error}
        </p>
      )}
    </div>
  );
}
