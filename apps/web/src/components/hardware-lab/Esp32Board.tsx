"use client";

import { BOARD_CONFIG, SIGNAL_KEYS } from "@/lib/gpio-config.generated";
import { signalAsserted, signalValue } from "@/lib/hardware-lab";
import type { Telemetry } from "@/lib/types";

interface Props {
  telemetry: Telemetry | null;
  offline: boolean;
  firmware?: string | null;
  model?: string | null;
}

export function Esp32Board({ telemetry, offline, firmware, model }: Props) {
  const sensors = telemetry?.sensors ?? null;
  const left = SIGNAL_KEYS.filter((_, i) => i % 2 === 0);
  const right = SIGNAL_KEYS.filter((_, i) => i % 2 === 1);

  return (
    <div className="rounded-2xl border border-gateos-border bg-[#0a1018] p-5">
      <div className="mb-4 flex items-start justify-between gap-3">
        <div>
          <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-gateos-muted">
            Virtual controller
          </p>
          <h3 className="mt-1 text-lg text-white">ESP32-S3 Lab Board</h3>
          <p className="mt-1 font-mono text-[11px] text-gateos-muted">
            {model || "esp32-s3"} · fw {firmware || "n/a"} · {BOARD_CONFIG.voltage}
          </p>
        </div>
        {offline && (
          <span className="rounded bg-rose-900/60 px-2 py-0.5 font-mono text-[10px] uppercase text-rose-200">
            Offline
          </span>
        )}
      </div>

      <div className="grid gap-4 md:grid-cols-[1fr_220px_1fr]">
        <PinColumn side="left" keys={left} sensors={sensors} />
        <div className="relative mx-auto aspect-[3/4] w-full max-w-[220px] rounded-xl border border-[#3d4d63] bg-gradient-to-b from-[#1a2740] to-[#0f1624] p-3 shadow-inner">
          <div className="rounded-md border border-gateos-border/80 bg-black/30 px-2 py-3 text-center">
            <p className="font-mono text-[10px] uppercase text-gateos-accent">ESP32-S3</p>
            <p className="mt-2 font-mono text-[11px] text-gateos-muted">USB · UART · Wi‑Fi</p>
            <p className="mt-4 text-xs text-white">
              {telemetry?.gate_state ?? "UNKNOWN"}
            </p>
            <p className="mt-1 font-mono text-[11px] text-gateos-muted">
              {(telemetry?.position_pct ?? 0).toFixed(1)}%
            </p>
          </div>
          <div className="mt-3 grid grid-cols-3 gap-1">
            {BOARD_CONFIG.power_rails.map((r) => (
              <div
                key={r.id}
                className="rounded border border-gateos-border/70 px-1 py-1 text-center font-mono text-[9px] text-gateos-muted"
                title={r.description}
              >
                {r.label}
              </div>
            ))}
          </div>
        </div>
        <PinColumn side="right" keys={right} sensors={sensors} />
      </div>
    </div>
  );
}

function PinColumn({
  side,
  keys,
  sensors,
}: {
  side: "left" | "right";
  keys: typeof SIGNAL_KEYS;
  sensors: Telemetry["sensors"] | null;
}) {
  return (
    <div className="space-y-2">
      {keys.map((key) => {
        const cfg = BOARD_CONFIG.signals[key];
        const val = signalValue(sensors, key);
        const on = signalAsserted(sensors, key);
        return (
          <div
            key={key}
            className={`flex items-center gap-2 rounded-lg border border-gateos-border/80 bg-black/20 px-2.5 py-2 ${
              side === "right" ? "flex-row-reverse text-right" : ""
            }`}
          >
            <span
              className={`h-2.5 w-2.5 shrink-0 rounded-full ${
                val === null ? "bg-zinc-600" : on ? "bg-emerald-400" : "bg-zinc-600"
              }`}
            />
            <div className="min-w-0">
              <p className="truncate text-xs text-white">{cfg.label}</p>
              <p className="font-mono text-[10px] text-gateos-muted">
                GPIO{cfg.gpio} · {cfg.direction}
              </p>
            </div>
          </div>
        );
      })}
    </div>
  );
}
