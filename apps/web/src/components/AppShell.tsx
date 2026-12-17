"use client";

import { useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import clsx from "clsx";
import { useAuth } from "@/lib/auth";
import { useRealtime } from "@/lib/realtime";

const NAV = [
  { href: "/overview", label: "Overview" },
  { href: "/gates", label: "Gates" },
  { href: "/simulator", label: "Gate Simulator" },
  { href: "/hardware", label: "Hardware Lab" },
  { href: "/devices", label: "Devices" },
  { href: "/access", label: "Access" },
  { href: "/automations", label: "Automations" },
  { href: "/events", label: "Event Logs" },
  { href: "/diagnostics", label: "Diagnostics" },
  { href: "/settings", label: "Settings" },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, organizations, orgId, setOrgId, logout, ready, accessToken } = useAuth();
  const { connected } = useRealtime();

  useEffect(() => {
    if (ready && !accessToken) {
      router.replace("/login");
    }
  }, [ready, accessToken, router]);

  if (!ready) {
    return (
      <div className="flex min-h-screen items-center justify-center text-gateos-muted">
        Loading…
      </div>
    );
  }

  if (!accessToken) {
    return null;
  }

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[240px_1fr]">
      <aside className="border-b border-gateos-border bg-[#0c121b]/90 lg:border-b-0 lg:border-r">
        <div className="flex items-center justify-between px-5 py-5 lg:block">
          <div>
            <p className="font-mono text-[10px] uppercase tracking-[0.25em] text-gateos-accent">
              GateOS
            </p>
            <h1 className="mt-1 text-lg font-semibold text-white">Control</h1>
          </div>
          <div className="mt-0 flex items-center gap-2 lg:mt-4">
            <span
              className={clsx(
                "h-2 w-2 rounded-full",
                connected ? "bg-emerald-400" : "bg-rose-400",
              )}
            />
            <span className="font-mono text-[10px] uppercase text-gateos-muted">
              WS {connected ? "live" : "offline"}
            </span>
          </div>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-3 pb-3 lg:flex-col lg:overflow-visible">
          {NAV.map((item) => {
            const active = pathname === item.href || pathname.startsWith(item.href + "/");
            return (
              <Link
                key={item.href}
                href={item.href}
                className={clsx(
                  "whitespace-nowrap rounded-lg px-3 py-2 text-sm transition",
                  active
                    ? "bg-white/10 text-white"
                    : "text-gateos-muted hover:bg-white/5 hover:text-white",
                )}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>
        <div className="hidden border-t border-gateos-border p-4 lg:block">
          <p className="truncate text-sm text-white">{user?.full_name}</p>
          <p className="truncate font-mono text-[11px] text-gateos-muted">{user?.email}</p>
          <select
            className="mt-3 w-full rounded-lg border border-gateos-border bg-[#121821] px-2 py-1.5 text-xs text-white"
            value={orgId ?? ""}
            onChange={(e) => setOrgId(e.target.value)}
          >
            {organizations.map((o) => (
              <option key={o.id} value={o.id}>
                {o.name}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => {
              logout();
              router.push("/login");
            }}
            className="mt-3 text-xs text-gateos-muted hover:text-white"
          >
            Sign out
          </button>
        </div>
      </aside>
      <main className="min-w-0 px-4 py-6 sm:px-8">{children}</main>
    </div>
  );
}
