/** Developer control API for the virtual gate controller (not the product backend). */

const SIM_URL = process.env.NEXT_PUBLIC_SIMULATOR_URL ?? "http://localhost:8100";

export interface SimulatorInfo {
  device_id: string;
  device_name: string;
  open_duration_sec: number;
  close_duration_sec: number;
  mqtt_connected: boolean;
  hardware: {
    gate_state: string;
    position_pct: number;
    sensors: Record<string, boolean>;
  };
}

async function simRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(`${SIM_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
  }
  return res.json() as Promise<T>;
}

export const simulatorApi = {
  info: () => simRequest<SimulatorInfo>("/info"),
  health: () =>
    simRequest<{
      status: string;
      mqtt_connected: boolean;
      gate_state: string;
      position_pct: number;
    }>("/health"),
  setSpeed: (open_duration_sec: number, close_duration_sec: number) =>
    simRequest<{ ok: boolean; open_duration_sec: number; close_duration_sec: number }>(
      "/config/speed",
      {
        method: "POST",
        body: JSON.stringify({ open_duration_sec, close_duration_sec }),
      },
    ),
  injectFault: (fault: string) =>
    simRequest<{ ok: boolean }>("/faults", {
      method: "POST",
      body: JSON.stringify({ fault }),
    }),
  clearFaults: () => simRequest<{ ok: boolean }>("/faults/clear", { method: "POST" }),
};
