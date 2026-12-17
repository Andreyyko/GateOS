"use client";

import clsx from "clsx";
import type { GateState, SensorSignals } from "@/lib/types";
import { GateStateBadge } from "./StatusBadge";

interface Props {
  state: GateState;
  positionPct: number;
  sensors?: SensorSignals | null;
  offline?: boolean;
  className?: string;
}

export function GateVisualizer({
  state,
  positionPct,
  sensors,
  offline,
  className,
}: Props) {
  const pct = Math.max(0, Math.min(100, positionPct));
  // Dual swinging / sliding leaves: 0 = closed (meet center), 100 = fully open
  const openAmount = pct;
  const leftOffset = -openAmount * 0.42;
  const rightOffset = openAmount * 0.42;

  return (
    <div className={clsx("relative overflow-hidden rounded-2xl border border-gateos-border bg-[#0a1018]", className)}>
      <div className="flex items-center justify-between border-b border-gateos-border px-4 py-3">
        <div>
          <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-gateos-muted">
            Live position
          </p>
          <p className="mt-1 font-mono text-sm text-white">{pct.toFixed(1)}%</p>
        </div>
        <div className="flex items-center gap-2">
          {offline && (
            <span className="rounded bg-rose-900/60 px-2 py-0.5 font-mono text-[10px] uppercase text-rose-200">
              Offline / Unknown
            </span>
          )}
          <GateStateBadge state={offline ? "UNKNOWN" : state} />
        </div>
      </div>

      <div className="relative mx-auto aspect-[16/9] w-full max-w-3xl p-6">
        {/* Driveway / road */}
        <div className="absolute inset-x-10 bottom-8 top-16 rounded-sm bg-gradient-to-b from-[#1a2330] to-[#121820]">
          <div className="absolute inset-x-0 top-1/2 h-px bg-amber-500/30" />
          <div className="absolute inset-x-[20%] top-1/2 h-px border-t border-dashed border-amber-400/40" />
        </div>

        {/* Posts */}
        <div className="absolute bottom-8 left-8 top-14 w-3 rounded-sm bg-[#2a3545] shadow-lg" />
        <div className="absolute bottom-8 right-8 top-14 w-3 rounded-sm bg-[#2a3545] shadow-lg" />

        {/* Gate leaves */}
        <div className="absolute bottom-10 left-[14%] right-[14%] top-16 overflow-hidden">
          <div
            className="absolute inset-y-0 left-0 w-1/2 origin-left transition-transform duration-150 ease-linear"
            style={{ transform: `translateX(${leftOffset}%)` }}
          >
            <GateLeaf side="left" moving={state === "OPENING" || state === "CLOSING"} />
          </div>
          <div
            className="absolute inset-y-0 right-0 w-1/2 origin-right transition-transform duration-150 ease-linear"
            style={{ transform: `translateX(${rightOffset}%)` }}
          >
            <GateLeaf side="right" moving={state === "OPENING" || state === "CLOSING"} />
          </div>
        </div>

        {/* Progress rail */}
        <div className="absolute bottom-3 left-10 right-10 h-1.5 overflow-hidden rounded-full bg-white/5">
          <div
            className="h-full rounded-full bg-gateos-accent transition-[width] duration-150"
            style={{ width: `${pct}%` }}
          />
        </div>
      </div>

      {sensors && (
        <div className="grid grid-cols-2 gap-2 border-t border-gateos-border p-4 sm:grid-cols-4">
          <SensorChip label="Limit closed" on={sensors.limit_closed} />
          <SensorChip label="Limit open" on={sensors.limit_open} />
          <SensorChip label="Obstruction" on={sensors.obstruction} warn />
          <SensorChip label="Photoelectric" on={sensors.photoelectric} warn />
          <SensorChip label="Motor relay" on={sensors.motor_relay} />
          <SensorChip label="Power OK" on={sensors.power_ok} />
          <SensorChip label="Dir open" on={sensors.direction_open} />
          <SensorChip label="Dir close" on={sensors.direction_close} />
        </div>
      )}
    </div>
  );
}

function GateLeaf({ side, moving }: { side: "left" | "right"; moving: boolean }) {
  return (
    <div
      className={clsx(
        "h-full border border-[#3d4d63] bg-gradient-to-b from-[#2b384a] to-[#1c2633]",
        side === "left" ? "rounded-l-md border-r-0" : "rounded-r-md border-l-0",
        moving && "shadow-[0_0_20px_rgba(61,156,240,0.15)]",
      )}
    >
      <div className="flex h-full flex-col justify-between p-2">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className="h-px bg-white/10" />
        ))}
      </div>
    </div>
  );
}

function SensorChip({
  label,
  on,
  warn,
}: {
  label: string;
  on: boolean;
  warn?: boolean;
}) {
  return (
    <div className="flex items-center gap-2 rounded-lg border border-gateos-border/80 bg-black/20 px-2.5 py-2">
      <span
        className={clsx(
          "h-2 w-2 rounded-full",
          on ? (warn ? "bg-amber-400" : "bg-emerald-400") : "bg-zinc-600",
        )}
      />
      <span className="font-mono text-[10px] uppercase tracking-wide text-gateos-muted">
        {label}
      </span>
    </div>
  );
}
