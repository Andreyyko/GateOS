import type { Device, SensorSignals, Telemetry } from "@/lib/types";
import { BOARD_CONFIG, type SensorSignalKey } from "@/lib/gpio-config.generated";

export type DataSourceKind = "simulated" | "hardware" | "unknown";

export function classifyDataSource(device: Device | undefined): DataSourceKind {
  if (!device) return "unknown";
  if (device.device_type === "VIRTUAL" || device.external_id.startsWith("sim-")) {
    return "simulated";
  }
  if (device.device_type === "ESP32_S3" || device.external_id.startsWith("esp32-")) {
    return "hardware";
  }
  return "unknown";
}

export function telemetryAgeMs(telemetry: Telemetry | null | undefined): number | null {
  if (!telemetry?.timestamp) return null;
  const t = Date.parse(telemetry.timestamp);
  if (Number.isNaN(t)) return null;
  return Date.now() - t;
}

export function signalValue(
  sensors: SensorSignals | null | undefined,
  key: SensorSignalKey,
): boolean | null {
  if (!sensors || !(key in sensors)) return null;
  return Boolean(sensors[key as keyof SensorSignals]);
}

export function signalAsserted(
  sensors: SensorSignals | null | undefined,
  key: SensorSignalKey,
): boolean {
  const v = signalValue(sensors, key);
  return v === true;
}

export function gpioLabel(key: SensorSignalKey): string {
  const cfg = BOARD_CONFIG.signals[key];
  return `GPIO${cfg.gpio}`;
}

export function componentError(
  key: SensorSignalKey,
  sensors: SensorSignals | null | undefined,
  offline: boolean,
): string | null {
  if (offline) return "Device offline — showing last known sample if any";
  if (!sensors) return "No telemetry sample yet";
  if (!(key in sensors)) return "Signal missing from telemetry";
  if (key === "power_ok" && sensors.power_ok === false) return "Power rail fault";
  if ((key === "obstruction" || key === "photoelectric") && sensors[key]) {
    return "Safety input asserted";
  }
  return null;
}

export const WARN_KEYS: SensorSignalKey[] = ["obstruction", "photoelectric"];
