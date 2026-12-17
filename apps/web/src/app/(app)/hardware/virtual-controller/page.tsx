"use client";

import { useEffect, useMemo, useState } from "react";
import { CommandBar } from "@/components/CommandBar";
import { Esp32Board } from "@/components/hardware-lab/Esp32Board";
import { useHardwareLabDevice } from "@/components/hardware-lab/HardwareLabShell";
import { GateVisualizer } from "@/components/GateVisualizer";
import { api } from "@/lib/api";
import { simulatorApi } from "@/lib/simulator";
import { useRealtime } from "@/lib/realtime";
import type { Gate } from "@/lib/types";

const FAULTS = [
  "OBSTRUCTION",
  "PHOTOELECTRIC",
  "SENSOR_MALFUNCTION",
  "MOTOR_JAM",
  "POWER_LOSS",
] as const;

export default function VirtualControllerPage() {
  const { device } = useHardwareLabDevice();
  const { gates, upsertGates } = useRealtime();
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    api.gates().then((g) => upsertGates(g.items)).catch(() => undefined);
  }, [upsertGates]);

  const gate = useMemo(() => {
    const list = Object.values(gates) as Gate[];
    if (!device) return list[0];
    return (
      list.find((g) => g.primary_device_id === device.id) ||
      list[0]
    );
  }, [gates, device]);

  const offline = !device || device.connection_status !== "ONLINE";
  const telemetry = device?.last_telemetry ?? null;
  const state = gate?.reported_state ?? telemetry?.gate_state ?? "UNKNOWN";
  const position = gate?.position_pct ?? telemetry?.position_pct ?? 0;

  async function inject(fault: string) {
    setMsg(null);
    try {
      if (gate) {
        await api.injectFault(gate.id, fault);
        setMsg(`Fault ${fault} issued via API → MQTT`);
      } else {
        await simulatorApi.injectFault(fault);
        setMsg(`Fault ${fault} via simulator control API`);
      }
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Fault failed");
    }
  }

  if (!device) {
    return <p className="text-sm text-gateos-muted">No device available.</p>;
  }

  return (
    <div className="space-y-8">
      <Esp32Board
        telemetry={telemetry}
        offline={offline}
        firmware={device.firmware_version}
        model={device.hardware_model}
      />

      <div className="grid gap-6 xl:grid-cols-2">
        <GateVisualizer
          state={state}
          positionPct={position}
          sensors={telemetry?.sensors}
          offline={offline}
        />
        <div className="space-y-4">
          {gate ? (
            <div className="rounded-2xl border border-gateos-border bg-gateos-panel/50 p-5">
              <h3 className="text-sm font-medium text-white">Commands · {gate.name}</h3>
              <p className="mt-1 text-xs text-gateos-muted">
                REST → MQTT → device → telemetry → WebSocket (no optimistic UI).
              </p>
              <div className="mt-4">
                <CommandBar gateId={gate.id} disabled={offline && !device} />
              </div>
            </div>
          ) : (
            <p className="text-sm text-gateos-muted">No linked gate for commands.</p>
          )}

          <div className="rounded-2xl border border-gateos-border bg-gateos-panel/50 p-5">
            <h3 className="text-sm font-medium text-white">Fault injection</h3>
            <div className="mt-3 flex flex-wrap gap-2">
              {FAULTS.map((f) => (
                <button
                  key={f}
                  type="button"
                  onClick={() => inject(f)}
                  className="rounded-lg border border-amber-800/60 bg-amber-950/30 px-3 py-1.5 font-mono text-[11px] uppercase text-amber-100"
                >
                  {f.replaceAll("_", " ")}
                </button>
              ))}
            </div>
            {msg && (
              <p className="mt-3 font-mono text-xs text-gateos-muted">{msg}</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
