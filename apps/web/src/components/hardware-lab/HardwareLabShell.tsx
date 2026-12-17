"use client";

import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import clsx from "clsx";
import { PageHeader } from "@/components/PageHeader";
import { ConnectionBadge } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import { useRealtime } from "@/lib/realtime";
import { classifyDataSource } from "@/lib/hardware-lab";
import type { Device } from "@/lib/types";

const TABS = [
  { href: "/hardware", label: "Circuit View", exact: true },
  { href: "/hardware/virtual-controller", label: "Virtual Controller" },
  { href: "/hardware/live-diagnostics", label: "Live Diagnostics" },
];

interface LabCtx {
  device: Device | undefined;
  deviceId: string | null;
  setDeviceId: (id: string) => void;
  list: Device[];
}

const HardwareLabDeviceContext = createContext<LabCtx | null>(null);

export function useHardwareLabDevice() {
  const ctx = useContext(HardwareLabDeviceContext);
  if (!ctx) throw new Error("useHardwareLabDevice requires HardwareLabShell");
  return ctx;
}

export function HardwareLabShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const { devices, upsertDevices, connected } = useRealtime();
  const [deviceId, setDeviceId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const page = await api.devices();
        if (cancelled) return;
        upsertDevices(page.items);
        setDeviceId((prev) => prev ?? page.items[0]?.id ?? null);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [upsertDevices]);

  const list = useMemo(
    () => (Object.values(devices) as Device[]).sort((a, b) => a.name.localeCompare(b.name)),
    [devices],
  );
  const device = deviceId ? devices[deviceId] : undefined;
  const source = classifyDataSource(device);

  const value = useMemo(
    () => ({ device, deviceId, setDeviceId, list }),
    [device, deviceId, list],
  );

  return (
    <div>
      <PageHeader
        title="Hardware Lab"
        description="ESP32-S3 conceptual controller, wiring, and live GPIO states from backend telemetry — not DoorHan OEM schematics."
        actions={
          <div className="flex flex-wrap items-center gap-3">
            <span className="font-mono text-[11px] uppercase text-gateos-muted">
              WS {connected ? "live" : "offline"}
            </span>
            {list.length > 0 && (
              <select
                className="rounded-lg border border-gateos-border bg-gateos-panel px-3 py-2 text-sm text-white"
                value={deviceId ?? ""}
                onChange={(e) => setDeviceId(e.target.value)}
              >
                {list.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
            )}
          </div>
        }
      />

      {error && (
        <p className="mb-4 rounded-xl border border-rose-800 bg-rose-950/40 px-4 py-3 text-sm text-rose-200">
          {error}
        </p>
      )}

      <div className="mb-6 flex flex-wrap items-center gap-3">
        {device && <ConnectionBadge status={device.connection_status} />}
        <span
          className={clsx(
            "rounded px-2 py-0.5 font-mono text-[10px] uppercase",
            source === "simulated"
              ? "bg-sky-900/50 text-sky-100"
              : source === "hardware"
                ? "bg-emerald-900/50 text-emerald-100"
                : "bg-zinc-800 text-zinc-300",
          )}
        >
          {source === "simulated"
            ? "Simulated data (Python)"
            : source === "hardware"
              ? "Hardware / firmware data"
              : "Unknown source"}
        </span>
        {device && (
          <span className="font-mono text-xs text-gateos-muted">{device.external_id}</span>
        )}
      </div>

      <nav className="mb-8 flex gap-1 overflow-x-auto border-b border-gateos-border pb-px">
        {TABS.map((tab) => {
          const active = tab.exact
            ? pathname === tab.href
            : pathname === tab.href || pathname.startsWith(`${tab.href}/`);
          return (
            <Link
              key={tab.href}
              href={tab.href}
              className={clsx(
                "whitespace-nowrap border-b-2 px-4 py-2 text-sm transition",
                active
                  ? "border-gateos-accent text-white"
                  : "border-transparent text-gateos-muted hover:text-white",
              )}
            >
              {tab.label}
            </Link>
          );
        })}
      </nav>

      <HardwareLabDeviceContext.Provider value={value}>
        {children}
      </HardwareLabDeviceContext.Provider>
    </div>
  );
}
