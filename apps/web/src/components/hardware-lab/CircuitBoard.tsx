"use client";

import { useMemo, useState } from "react";
import { BOARD_CONFIG, SIGNAL_KEYS, type SensorSignalKey } from "@/lib/gpio-config.generated";
import {
  componentError,
  gpioLabel,
  signalAsserted,
  signalValue,
  WARN_KEYS,
} from "@/lib/hardware-lab";
import type { Telemetry } from "@/lib/types";

interface Props {
  telemetry: Telemetry | null;
  offline: boolean;
}

const LAYOUT: Record<
  SensorSignalKey | "esp32",
  { x: number; y: number; w: number; h: number }
> = {
  esp32: { x: 40, y: 140, w: 180, h: 240 },
  motor_relay: { x: 320, y: 120, w: 140, h: 70 },
  direction_open: { x: 320, y: 210, w: 140, h: 60 },
  direction_close: { x: 320, y: 290, w: 140, h: 60 },
  limit_open: { x: 560, y: 60, w: 160, h: 58 },
  limit_closed: { x: 560, y: 140, w: 160, h: 58 },
  photoelectric: { x: 560, y: 220, w: 160, h: 58 },
  obstruction: { x: 560, y: 300, w: 160, h: 58 },
  manual_button: { x: 560, y: 380, w: 160, h: 58 },
  power_ok: { x: 320, y: 380, w: 140, h: 58 },
};

export function CircuitBoard({ telemetry, offline }: Props) {
  const sensors = telemetry?.sensors ?? null;
  const [selected, setSelected] = useState<SensorSignalKey | "esp32">("esp32");

  const detail = useMemo(() => {
    if (selected === "esp32") {
      return {
        name: "ESP32-S3",
        gpio: "MCU",
        state: offline ? "OFFLINE" : "ONLINE",
        connection: "MQTT device controller",
        description: BOARD_CONFIG.description,
        error: offline ? "Controller unreachable" : null,
      };
    }
    const cfg = BOARD_CONFIG.signals[selected];
    const val = signalValue(sensors, selected);
    const err = componentError(selected, sensors, offline);
    return {
      name: cfg.label,
      gpio: gpioLabel(selected),
      state:
        val === null ? "UNKNOWN" : val ? "ASSERTED" : "IDLE",
      connection: `${cfg.direction.toUpperCase()} · active-${cfg.active} · ${cfg.component}`,
      description: cfg.description,
      error: err,
    };
  }, [selected, sensors, offline]);

  return (
    <div className="grid gap-6 xl:grid-cols-[1.5fr_1fr]">
      <div className="overflow-hidden rounded-2xl border border-gateos-border bg-[#0a1018]">
        <div className="flex items-center justify-between border-b border-gateos-border px-4 py-3">
          <div>
            <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-gateos-muted">
              Circuit view
            </p>
            <p className="mt-1 text-sm text-white">
              {telemetry
                ? `${telemetry.gate_state} · ${telemetry.position_pct.toFixed(1)}%`
                : "Awaiting telemetry"}
            </p>
          </div>
          {offline && (
            <span className="rounded bg-rose-900/60 px-2 py-0.5 font-mono text-[10px] uppercase text-rose-200">
              Offline / last-known
            </span>
          )}
        </div>

        <svg viewBox="0 0 780 480" className="h-auto w-full" role="img">
          <rect x="16" y="16" width="748" height="448" rx="16" fill="#101820" stroke="#1e2a3a" />

          {BOARD_CONFIG.connections
            .filter((c) => c.signal)
            .map((c) => {
              const key = c.signal as SensorSignalKey;
              const active = signalAsserted(sensors, key);
              const warn = WARN_KEYS.includes(key) && active;
              const from = LAYOUT.esp32;
              const to = LAYOUT[key];
              const x1 = from.x + from.w;
              const y1 = from.y + from.h / 2;
              const x2 = to.x;
              const y2 = to.y + to.h / 2;
              return (
                <path
                  key={`${c.from}-${c.to}`}
                  d={`M${x1} ${y1} C${(x1 + x2) / 2} ${y1}, ${(x1 + x2) / 2} ${y2}, ${x2} ${y2}`}
                  fill="none"
                  stroke={active ? (warn ? "#e8a838" : "#3ecf8e") : "#2b3b52"}
                  strokeWidth={active ? 3 : 2}
                  className={active ? "transition-all duration-150" : undefined}
                  opacity={offline && !sensors ? 0.35 : 1}
                />
              );
            })}

          <BoardNode
            id="esp32"
            x={LAYOUT.esp32.x}
            y={LAYOUT.esp32.y}
            w={LAYOUT.esp32.w}
            h={LAYOUT.esp32.h}
            title="ESP32-S3"
            subtitle={BOARD_CONFIG.voltage}
            active={!offline}
            selected={selected === "esp32"}
            onSelect={() => setSelected("esp32")}
          />

          {SIGNAL_KEYS.map((key) => {
            const box = LAYOUT[key];
            const cfg = BOARD_CONFIG.signals[key];
            const val = signalValue(sensors, key);
            const active = val === true;
            const warn = WARN_KEYS.includes(key);
            return (
              <BoardNode
                key={key}
                id={key}
                x={box.x}
                y={box.y}
                w={box.w}
                h={box.h}
                title={cfg.label}
                subtitle={`GPIO${cfg.gpio}`}
                active={active}
                warn={warn && active}
                unknown={val === null}
                selected={selected === key}
                onSelect={() => setSelected(key)}
              />
            );
          })}
        </svg>
      </div>

      <aside className="rounded-2xl border border-gateos-border bg-gateos-panel/50 p-5">
        <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-gateos-accent">
          Component
        </p>
        <h3 className="mt-2 text-xl text-white">{detail.name}</h3>
        <dl className="mt-4 space-y-3 text-sm">
          <Row label="GPIO / rail" value={detail.gpio} />
          <Row label="State" value={detail.state} />
          <Row label="Connection" value={detail.connection} />
        </dl>
        <p className="mt-5 text-sm leading-relaxed text-gateos-muted">{detail.description}</p>
        {detail.error && (
          <p className="mt-4 rounded-lg border border-amber-800/60 bg-amber-950/30 px-3 py-2 text-sm text-amber-100">
            {detail.error}
          </p>
        )}
        <p className="mt-6 font-mono text-[11px] text-gateos-muted">
          Pin map: {BOARD_CONFIG.id}. Assumptions documented in GPIO_MAPPING.md.
        </p>
      </aside>
    </div>
  );
}

function BoardNode({
  id,
  x,
  y,
  w,
  h,
  title,
  subtitle,
  active,
  warn,
  unknown,
  selected,
  onSelect,
}: {
  id: string;
  x: number;
  y: number;
  w: number;
  h: number;
  title: string;
  subtitle: string;
  active?: boolean;
  warn?: boolean;
  unknown?: boolean;
  selected: boolean;
  onSelect: () => void;
}) {
  const fill = unknown
    ? "rgba(40,40,48,0.9)"
    : active
      ? warn
        ? "rgba(232,168,56,0.18)"
        : "rgba(62,207,142,0.16)"
      : "rgba(18,24,33,0.95)";
  const stroke = selected
    ? "#3d9cf0"
    : unknown
      ? "#3a3a45"
      : active
        ? warn
          ? "#e8a838"
          : "#3ecf8e"
        : "#1e2a3a";

  return (
    <g role="button" tabIndex={0} className="cursor-pointer" onClick={onSelect}>
      <rect x={x} y={y} width={w} height={h} rx={12} fill={fill} stroke={stroke} strokeWidth={selected ? 2.5 : 1.5} />
      <circle
        cx={x + 16}
        cy={y + 16}
        r={4.5}
        fill={unknown ? "#666" : active ? (warn ? "#e8a838" : "#3ecf8e") : "#5b6b82"}
      />
      <text x={x + 28} y={y + 20} fill="#8b9bb4" fontSize="10" fontFamily="monospace">
        {subtitle}
      </text>
      <text x={x + 14} y={y + 42} fill="#e8eef7" fontSize="13" fontWeight="600">
        {title}
      </text>
      <title>{id}</title>
    </g>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4 border-b border-gateos-border/70 pb-2">
      <dt className="text-gateos-muted">{label}</dt>
      <dd className="max-w-[60%] text-right font-mono text-xs text-white">{value}</dd>
    </div>
  );
}
