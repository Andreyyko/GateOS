"use client";

import { HardwareLabShell } from "@/components/hardware-lab/HardwareLabShell";

export default function HardwareLabLayout({ children }: { children: React.ReactNode }) {
  return <HardwareLabShell>{children}</HardwareLabShell>;
}
