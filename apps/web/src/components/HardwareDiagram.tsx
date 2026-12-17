"use client";

import { useMemo, useState } from "react";
import clsx from "clsx";
import type { SensorSignals, Telemetry } from "@/lib/types";

export type HardwareNodeId =
  | "esp32"
  | "relay"
  | "motor"
  | "limit_open"
  | "limit_closed"
  | "photoelectric"
  | "obstruction"
  | "manual_button"
  | "power";

interface NodeInfo {
  id: HardwareNodeId;
  label: string;
  gpio: string;
  role: string;
  active: boolean;
  warn?: boolean;
  detail: string;
}

interface Props {
  telemetry: Telemetry | null;
  offline?: boolean;
  firmware?: string | null;
  model?: string | null;
}

export function HardwareDiagram({ telemetry, offline, firmware, model }: Props) {
  const sensors: SensorSignals | null = telemetry?.sensors ?? null;
  const [selected, setSelected] = useState<HardwareNodeId>("esp32");

  const nodes = useMemo<Record<HardwareNodeId, NodeInfo>>(() => {
    const s = sensors;
    return {
      esp32: {
        id: "esp32",
        label: "ESP32-S3",
        gpio: "MCU",
        role: "Controller",
        active: !offline,
        detail: offline
          ? "Controller unreachable — diagram shows last known signals only."
          : `Live MCU mirror. Firmware ${firmware || "unknown"}, model ${model || "unknown"}.`,
      },
      relay: {
        id: "relay",
        label: "Motor relay",
        gpio: "GPIO_MOTOR_RELAY",
        role: "Output",
        active: !!s?.motor_relay,
        detail: s?.motor_relay
          ? "Relay energized — motor drive enabled."
          : "Relay idle — motor drive off.",
      },
      motor: {
        id: "motor",
        label: "Motor output",
        gpio: "DIR_OPEN / DIR_CLOSE",
        role: "Actuator",
        active: !!(s?.direction_open || s?.direction_close),
        detail: s?.direction_open
          ? "Driving OPEN direction."
          : s?.direction_close
            ? "Driving CLOSE direction."
            : "No direction asserted.",
      },
      limit_open: {
        id: "limit_open",
        label: "Limit OPEN",
        gpio: "GPIO_LIMIT_OPEN",
        role: "Input",
        active: !!s?.limit_open,
        detail: s?.limit_open ? "Open limit engaged." : "Open limit released.",
      },
      limit_closed: {
        id: "limit_closed",
        label: "Limit CLOSED",
        gpio: "GPIO_LIMIT_CLOSED",
        role: "Input",
        active: !!s?.limit_closed,
        detail: s?.limit_closed ? "Closed limit engaged." : "Closed limit released.",
      },
      photoelectric: {
        id: "photoelectric",
        label: "Photoelectric",
        gpio: "GPIO_PHOTO",
        role: "Safety input",
        active: !!s?.photoelectric,
        warn: true,
        detail: s?.photoelectric
          ? "Beam interrupted — close path blocked."
          : "Beam clear.",
      },
      obstruction: {
        id: "obstruction",
        label: "Obstruction",
        gpio: "GPIO_OBSTRUCTION",
        role: "Safety input",
        active: !!s?.obstruction,
        warn: true,
        detail: s?.obstruction
          ? "Obstruction detected — unsafe to close."
          : "No obstruction reported.",
      },
      manual_button: {
        id: "manual_button",
        label: "Manual button",
        gpio: "GPIO_MANUAL",
        role: "Input",
        active: !!s?.manual_button,
        detail: s?.manual_button ? "Manual control pressed." : "Manual control idle.",
      },
      power: {
        id: "power",
        label: "Power OK",
        gpio: "GPIO_POWER_OK",
        role: "Power rail",
        active: s?.power_ok !== false,
        warn: s?.power_ok === false,
        detail:
          s?.power_ok === false
            ? "Power loss reported."
            : s
              ? "Power rail healthy."
              : "No telemetry yet.",
      },
    };
  }, [sensors, offline, firmware, model]);

  const selectedNode = nodes[selected];

  return (
    <div className="grid gap-6 xl:grid-cols-[1.4fr_1fr]">
      <div className="overflow-hidden rounded-2xl border border-gateos-border bg-[#0a1018]">
        <div className="flex items-center justify-between border-b border-gateos-border px-4 py-3">
          <div>
            <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-gateos-muted">
              Hardware diagram
            </p>
            <p className="mt-1 text-sm text-white">
              {telemetry
                ? `State ${telemetry.gate_state} · ${telemetry.position_pct.toFixed(1)}%`
                : "Awaiting telemetry"}
            </p>
          </div>
          {offline && (
            <span className="rounded bg-rose-900/60 px-2 py-0.5 font-mono text-[10px] uppercase text-rose-200">
              Offline
            </span>
          )}
        </div>

        <svg viewBox="0 0 920 520" className="h-auto w-full" role="img">
          <defs>
            <linearGradient id="board" x1="0" x2="1">
              <stop offset="0%" stopColor="#152033" />
              <stop offset="100%" stopColor="#101820" />
            </linearGradient>
          </defs>
          <rect x="24" y="24" width="872" height="472" rx="18" fill="url(#board)" stroke="#1e2a3a" />

          {/* Traces */}
          <path
            d="M210 180 H360 V260 H470"
            fill="none"
            stroke="#2b3b52"
            strokeWidth="3"
          />
          <path
            d="M210 260 H360"
            fill="none"
            stroke="#2b3b52"
            strokeWidth="3"
          />
          <path
            d="M520 180 H620 V120 H740"
            fill="none"
            stroke="#2b3b52"
            strokeWidth="3"
          />
          <path
            d="M520 260 H620 V340 H740"
            fill="none"
            stroke="#2b3b52"
            strokeWidth="3"
          />
          <path
            d="M210 340 H470"
            fill="none"
            stroke="#2b3b52"
            strokeWidth="3"
          />
          <path
            d="M470 300 V400 H620"
            fill="none"
            stroke="#2b3b52"
            strokeWidth="3"
          />

          <NodeBox
            x={60}
            y={150}
            w={150}
            h={220}
            node={nodes.esp32}
            selected={selected === "esp32"}
            onSelect={setSelected}
          />
          <NodeBox
            x={380}
            y={150}
            w={140}
            h={80}
            node={nodes.relay}
            selected={selected === "relay"}
            onSelect={setSelected}
          />
          <NodeBox
            x={380}
            y={250}
            w={140}
            h={80}
            node={nodes.motor}
            selected={selected === "motor"}
            onSelect={setSelected}
          />
          <NodeBox
            x={700}
            y={70}
            w={160}
            h={70}
            node={nodes.limit_open}
            selected={selected === "limit_open"}
            onSelect={setSelected}
          />
          <NodeBox
            x={700}
            y={160}
            w={160}
            h={70}
            node={nodes.limit_closed}
            selected={selected === "limit_closed"}
            onSelect={setSelected}
          />
          <NodeBox
            x={700}
            y={250}
            w={160}
            h={70}
            node={nodes.photoelectric}
            selected={selected === "photoelectric"}
            onSelect={setSelected}
          />
          <NodeBox
            x={700}
            y={340}
            w={160}
            h={70}
            node={nodes.obstruction}
            selected={selected === "obstruction"}
            onSelect={setSelected}
          />
          <NodeBox
            x={60}
            y={400}
            w={150}
            h={60}
            node={nodes.manual_button}
            selected={selected === "manual_button"}
            onSelect={setSelected}
          />
          <NodeBox
            x={380}
            y={400}
            w={140}
            h={60}
            node={nodes.power}
            selected={selected === "power"}
            onSelect={setSelected}
          />
        </svg>
      </div>

      <aside className="rounded-2xl border border-gateos-border bg-gateos-panel/50 p-5">
        <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-gateos-accent">
          Component
        </p>
        <h3 className="mt-2 text-xl text-white">{selectedNode.label}</h3>
        <dl className="mt-4 space-y-3 text-sm">
          <Row label="GPIO" value={selectedNode.gpio} />
          <Row label="Role" value={selectedNode.role} />
          <Row
            label="Signal"
            value={selectedNode.active ? (selectedNode.warn ? "ACTIVE / WARN" : "ACTIVE") : "IDLE"}
          />
        </dl>
        <p className="mt-5 text-sm leading-relaxed text-gateos-muted">{selectedNode.detail}</p>
        <p className="mt-6 font-mono text-[11px] text-gateos-muted">
          Source: device.last_telemetry.sensors — same truth as the gate simulator.
        </p>
      </aside>
    </div>
  );
}

function NodeBox({
  x,
  y,
  w,
  h,
  node,
  selected,
  onSelect,
}: {
  x: number;
  y: number;
  w: number;
  h: number;
  node: NodeInfo;
  selected: boolean;
  onSelect: (id: HardwareNodeId) => void;
}) {
  const fill = node.active
    ? node.warn
      ? "rgba(232,168,56,0.18)"
      : "rgba(62,207,142,0.16)"
    : "rgba(18,24,33,0.9)";
  const stroke = selected ? "#3d9cf0" : node.active ? (node.warn ? "#e8a838" : "#3ecf8e") : "#1e2a3a";

  return (
    <g
      role="button"
      tabIndex={0}
      className="cursor-pointer"
      onClick={() => onSelect(node.id)}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") onSelect(node.id);
      }}
    >
      <rect
        x={x}
        y={y}
        width={w}
        height={h}
        rx={12}
        fill={fill}
        stroke={stroke}
        strokeWidth={selected ? 2.5 : 1.5}
      />
      <circle
        cx={x + 18}
        cy={y + 18}
        r={5}
        className={clsx(node.active ? "opacity-100" : "opacity-40")}
        fill={node.active ? (node.warn ? "#e8a838" : "#3ecf8e") : "#5b6b82"}
      />
      <text x={x + 30} y={y + 22} fill="#8b9bb4" fontSize="10" fontFamily="monospace">
        {node.gpio}
      </text>
      <text x={x + 16} y={y + 46} fill="#e8eef7" fontSize="14" fontWeight="600">
        {node.label}
      </text>
    </g>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4 border-b border-gateos-border/70 pb-2">
      <dt className="text-gateos-muted">{label}</dt>
      <dd className="font-mono text-xs text-white">{value}</dd>
    </div>
  );
}
