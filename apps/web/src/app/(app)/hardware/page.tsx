"use client";

import { CircuitBoard } from "@/components/hardware-lab/CircuitBoard";
import { useHardwareLabDevice } from "@/components/hardware-lab/HardwareLabShell";
import { BOARD_CONFIG } from "@/lib/gpio-config.generated";

export default function HardwareCircuitPage() {
  const { device } = useHardwareLabDevice();
  const offline = !device || device.connection_status !== "ONLINE";

  if (!device) {
    return <p className="text-sm text-gateos-muted">No device available.</p>;
  }

  return (
    <div className="space-y-4">
      <p className="text-sm text-gateos-muted">
        Wiring reflects the GateOS lab board profile <code className="text-gateos-accent">{BOARD_CONFIG.id}</code>.
        Active paths highlight from live <code>last_telemetry.sensors</code>.
      </p>
      <CircuitBoard telemetry={device.last_telemetry} offline={offline} />
      <details className="rounded-xl border border-gateos-border bg-gateos-panel/30 px-4 py-3 text-sm text-gateos-muted">
        <summary className="cursor-pointer text-white">Electrical assumptions</summary>
        <ul className="mt-3 list-disc space-y-1 pl-5">
          {BOARD_CONFIG.assumptions.map((a) => (
            <li key={a}>{a}</li>
          ))}
        </ul>
      </details>
    </div>
  );
}
