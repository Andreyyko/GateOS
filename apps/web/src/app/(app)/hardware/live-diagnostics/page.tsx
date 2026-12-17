"use client";

import { LiveDiagnosticsPanel } from "@/components/hardware-lab/LiveDiagnosticsPanel";
import { useHardwareLabDevice } from "@/components/hardware-lab/HardwareLabShell";

export default function LiveDiagnosticsPage() {
  const { device } = useHardwareLabDevice();
  return <LiveDiagnosticsPanel device={device} />;
}
