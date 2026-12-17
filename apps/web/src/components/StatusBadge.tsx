import clsx from "clsx";
import type { ConnectionStatus, GateState } from "@/lib/types";

const gateColors: Record<GateState, string> = {
  CLOSED: "bg-slate-700 text-slate-100",
  OPENING: "bg-sky-700/80 text-sky-100",
  OPEN: "bg-emerald-700/80 text-emerald-50",
  CLOSING: "bg-amber-700/80 text-amber-50",
  STOPPED: "bg-orange-700/80 text-orange-50",
  FAULT: "bg-rose-700/80 text-rose-50",
  UNKNOWN: "bg-zinc-700 text-zinc-200",
};

const connColors: Record<ConnectionStatus, string> = {
  ONLINE: "bg-emerald-700/80 text-emerald-50",
  OFFLINE: "bg-rose-800/80 text-rose-50",
  UNKNOWN: "bg-zinc-700 text-zinc-200",
};

export function GateStateBadge({ state }: { state: GateState }) {
  return (
    <span
      className={clsx(
        "inline-flex rounded px-2 py-0.5 font-mono text-[11px] uppercase tracking-wide",
        gateColors[state] || gateColors.UNKNOWN,
      )}
    >
      {state}
    </span>
  );
}

export function ConnectionBadge({ status }: { status: ConnectionStatus }) {
  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1.5 rounded px-2 py-0.5 font-mono text-[11px] uppercase tracking-wide",
        connColors[status] || connColors.UNKNOWN,
      )}
    >
      <span
        className={clsx(
          "h-1.5 w-1.5 rounded-full",
          status === "ONLINE" ? "bg-emerald-300" : status === "OFFLINE" ? "bg-rose-300" : "bg-zinc-400",
        )}
      />
      {status}
    </span>
  );
}
