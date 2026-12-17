"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { api, configureApi } from "./api";
import type { Organization, User } from "./types";

const STORAGE_KEY = "gateos.auth.v1";

interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  user: User | null;
  orgId: string | null;
  organizations: Organization[];
}

interface AuthContextValue extends AuthState {
  ready: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  setOrgId: (id: string) => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function loadStored(): AuthState {
  if (typeof window === "undefined") {
    return {
      accessToken: null,
      refreshToken: null,
      user: null,
      orgId: null,
      organizations: [],
    };
  }
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) {
      return {
        accessToken: null,
        refreshToken: null,
        user: null,
        orgId: null,
        organizations: [],
      };
    }
    return JSON.parse(raw) as AuthState;
  } catch {
    return {
      accessToken: null,
      refreshToken: null,
      user: null,
      orgId: null,
      organizations: [],
    };
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({
    accessToken: null,
    refreshToken: null,
    user: null,
    orgId: null,
    organizations: [],
  });
  const [ready, setReady] = useState(false);

  useEffect(() => {
    setState(loadStored());
    setReady(true);
  }, []);

  useEffect(() => {
    configureApi(() => ({
      accessToken: state.accessToken,
      orgId: state.orgId,
    }));
    if (ready) {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    }
  }, [state, ready]);

  const login = useCallback(async (email: string, password: string) => {
    const tokens = await api.login(email, password);
    configureApi(() => ({
      accessToken: tokens.access_token,
      orgId: null,
    }));
    const orgs = await api.organizations();
    const orgId = orgs[0]?.id ?? null;
    setState({
      accessToken: tokens.access_token,
      refreshToken: tokens.refresh_token,
      user: tokens.user,
      orgId,
      organizations: orgs,
    });
  }, []);

  const logout = useCallback(() => {
    setState({
      accessToken: null,
      refreshToken: null,
      user: null,
      orgId: null,
      organizations: [],
    });
    localStorage.removeItem(STORAGE_KEY);
  }, []);

  const setOrgId = useCallback((id: string) => {
    setState((s) => ({ ...s, orgId: id }));
  }, []);

  const value = useMemo(
    () => ({ ...state, ready, login, logout, setOrgId }),
    [state, ready, login, logout, setOrgId],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth requires AuthProvider");
  return ctx;
}
