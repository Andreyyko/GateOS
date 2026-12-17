export type GateState =
  | "CLOSED"
  | "OPENING"
  | "OPEN"
  | "CLOSING"
  | "STOPPED"
  | "FAULT"
  | "UNKNOWN";

export type ConnectionStatus = "ONLINE" | "OFFLINE" | "UNKNOWN";
export type CommandAction = "OPEN" | "CLOSE" | "STOP" | "RESET_FAULT" | "INJECT_FAULT";
export type CommandStatus =
  | "PENDING"
  | "ACCEPTED"
  | "EXECUTING"
  | "COMPLETED"
  | "FAILED"
  | "EXPIRED";

export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  description: string | null;
}

export interface Site {
  id: string;
  organization_id: string;
  name: string;
  address: string | null;
  timezone: string;
}

export interface Gate {
  id: string;
  site_id: string;
  name: string;
  description: string | null;
  reported_state: GateState;
  position_pct: number | null;
  is_active: boolean;
  primary_device_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface SensorSignals {
  limit_open: boolean;
  limit_closed: boolean;
  photoelectric: boolean;
  obstruction: boolean;
  manual_button: boolean;
  power_ok: boolean;
  motor_relay: boolean;
  direction_open: boolean;
  direction_close: boolean;
}

export interface Telemetry {
  device_id: string;
  gate_state: GateState;
  position_pct: number;
  movement_progress_pct: number | null;
  sensors: SensorSignals;
  firmware_version?: string | null;
  uptime_sec?: number | null;
  rssi?: number | null;
  extras?: Record<string, unknown>;
  timestamp?: string;
}

export interface Device {
  id: string;
  organization_id: string;
  external_id: string;
  name: string;
  device_type: string;
  firmware_version: string | null;
  hardware_model: string | null;
  connection_status: ConnectionStatus;
  last_heartbeat_at: string | null;
  last_communication_at: string | null;
  ip_address: string | null;
  reported_state: GateState;
  capabilities: string[];
  last_error: string | null;
  last_telemetry: Telemetry | null;
  metadata?: Record<string, unknown>;
}

export interface Command {
  id: string;
  organization_id: string;
  gate_id: string | null;
  device_id: string;
  action: CommandAction;
  status: CommandStatus;
  message: string | null;
  issued_at: string;
  completed_at: string | null;
  gate_state_at_issue: GateState | null;
}

export interface DeviceEvent {
  id: string;
  organization_id: string;
  device_id: string | null;
  gate_id: string | null;
  event_type: string;
  severity: string;
  message: string | null;
  gate_state: GateState | null;
  occurred_at: string;
}

export interface Page<T> {
  items: T[];
  meta: { total: number; page: number; page_size: number; pages: number };
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: User;
}

export interface WsMessage {
  event: string;
  data: Record<string, unknown>;
}

export interface AccessCode {
  id: string;
  organization_id: string;
  site_id: string | null;
  gate_id: string | null;
  created_by_user_id: string | null;
  label: string;
  expires_at: string | null;
  max_uses: number | null;
  use_count: number;
  one_time: boolean;
  is_revoked: boolean;
  revoked_at: string | null;
  failed_attempts: number;
  locked_until: string | null;
  created_at: string;
  updated_at: string;
}

export interface AccessAttempt {
  id: string;
  access_code_id: string | null;
  organization_id: string | null;
  gate_id: string | null;
  success: boolean;
  reason: string | null;
  ip_address: string | null;
  attempted_at: string;
  created_at: string;
}

export interface Automation {
  id: string;
  organization_id: string;
  name: string;
  description: string | null;
  enabled: boolean;
  conditions: Record<string, unknown>;
  actions: Record<string, unknown>[];
  created_at: string;
  updated_at: string;
}

export interface AutomationExecution {
  id: string;
  automation_id: string;
  success: boolean;
  error_message: string | null;
  trigger_event: string | null;
  context: Record<string, unknown>;
  executed_at: string;
  created_at: string;
}
