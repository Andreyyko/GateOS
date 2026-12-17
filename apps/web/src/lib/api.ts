import type {
  AccessAttempt,
  AccessCode,
  Automation,
  AutomationExecution,
  Command,
  CommandAction,
  Device,
  DeviceEvent,
  Gate,
  Organization,
  Page,
  Site,
  TokenResponse,
  User,
} from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  body: unknown;
  constructor(status: number, message: string, body: unknown) {
    super(message);
    this.status = status;
    this.body = body;
  }
}

type TokenGetter = () => { accessToken: string | null; orgId: string | null };

let tokenGetter: TokenGetter = () => ({ accessToken: null, orgId: null });

export function configureApi(getter: TokenGetter) {
  tokenGetter = getter;
}

async function request<T>(
  path: string,
  options: RequestInit & { org?: boolean } = {},
): Promise<T> {
  const { accessToken, orgId } = tokenGetter();
  const headers = new Headers(options.headers);
  headers.set("Content-Type", "application/json");
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
  if (options.org !== false && orgId) headers.set("X-Organization-Id", orgId);

  const res = await fetch(`${API_URL}${path}`, { ...options, headers });
  const text = await res.text();
  const data = text ? JSON.parse(text) : null;
  if (!res.ok) {
    const msg =
      data?.error?.message || data?.detail?.error?.message || res.statusText || "Request failed";
    throw new ApiError(res.status, msg, data);
  }
  return data as T;
}

export const api = {
  login: (email: string, password: string) =>
    request<TokenResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
      org: false,
    }),
  register: (payload: {
    email: string;
    password: string;
    full_name: string;
    organization_name: string;
  }) =>
    request<TokenResponse>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
      org: false,
    }),
  me: () => request<User>("/api/v1/auth/me", { org: false }),
  organizations: () => request<Organization[]>("/api/v1/organizations", { org: false }),
  sites: () => request<Page<Site>>("/api/v1/sites"),
  gates: () => request<Page<Gate>>("/api/v1/gates"),
  gate: (id: string) => request<Gate>(`/api/v1/gates/${id}`),
  devices: () => request<Page<Device>>("/api/v1/devices"),
  device: (id: string) => request<Device>(`/api/v1/devices/${id}`),
  diagnostics: (id: string) =>
    request<{
      device: Device;
      linked_gate_ids: string[];
      heartbeat_stale: boolean;
      effective_ui_state: string;
      notes: string[];
    }>(`/api/v1/devices/${id}/diagnostics`),
  events: (params?: { gate_id?: string; page_size?: number }) => {
    const q = new URLSearchParams();
    if (params?.gate_id) q.set("gate_id", params.gate_id);
    q.set("page_size", String(params?.page_size ?? 50));
    return request<Page<DeviceEvent>>(`/api/v1/events?${q}`);
  },
  commands: (params?: { gate_id?: string }) => {
    const q = new URLSearchParams();
    if (params?.gate_id) q.set("gate_id", params.gate_id);
    q.set("page_size", "20");
    return request<Page<Command>>(`/api/v1/commands?${q}`);
  },
  issueCommand: (gateId: string, action: CommandAction, expiresIn = 30) =>
    request<Command>(`/api/v1/gates/${gateId}/commands`, {
      method: "POST",
      body: JSON.stringify({ action, expires_in: expiresIn }),
    }),
  injectFault: (gateId: string, fault: string) =>
    request<Command>(`/api/v1/gates/${gateId}/faults`, {
      method: "POST",
      body: JSON.stringify({ fault, expires_in: 30 }),
    }),
  health: () => request<{ status: string; phase: number }>("/health", { org: false }),

  accessCodes: (params?: { include_revoked?: boolean }) => {
    const q = new URLSearchParams();
    if (params?.include_revoked) q.set("include_revoked", "true");
    return request<Page<AccessCode>>(`/api/v1/access/codes?${q}`);
  },
  createAccessCode: (payload: {
    label: string;
    pin: string;
    gate_id?: string | null;
    site_id?: string | null;
    expires_at?: string | null;
    max_uses?: number | null;
    one_time?: boolean;
    issue_open_on_redeem?: boolean;
  }) =>
    request<{ code: AccessCode; pin: string }>("/api/v1/access/codes", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  revokeAccessCode: (id: string) =>
    request<AccessCode>(`/api/v1/access/codes/${id}/revoke`, { method: "POST" }),
  accessAttempts: () => request<Page<AccessAttempt>>("/api/v1/access/attempts"),
  redeemAccessCode: (payload: { pin: string; gate_id?: string | null }) =>
    request<{
      success: boolean;
      reason: string;
      access_code_id?: string | null;
      command_id?: string | null;
    }>("/api/v1/access/redeem", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  automations: () => request<Page<Automation>>("/api/v1/automations"),
  createAutomation: (payload: {
    name: string;
    description?: string;
    enabled?: boolean;
    conditions: Record<string, unknown>;
    actions: Record<string, unknown>[];
  }) =>
    request<Automation>("/api/v1/automations", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateAutomation: (
    id: string,
    payload: Partial<{
      name: string;
      description: string;
      enabled: boolean;
      conditions: Record<string, unknown>;
      actions: Record<string, unknown>[];
    }>,
  ) =>
    request<Automation>(`/api/v1/automations/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteAutomation: (id: string) =>
    request<{ message: string }>(`/api/v1/automations/${id}`, { method: "DELETE" }),
  automationExecutions: (automationId?: string) => {
    const q = new URLSearchParams();
    if (automationId) q.set("automation_id", automationId);
    return request<Page<AutomationExecution>>(`/api/v1/automations/executions?${q}`);
  },
};

export function wsUrl(token: string, orgId: string): string {
  const base = process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000/ws";
  const url = new URL(base);
  url.searchParams.set("token", token);
  url.searchParams.set("organization_id", orgId);
  return url.toString();
}
