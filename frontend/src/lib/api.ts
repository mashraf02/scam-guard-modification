import axios, { AxiosError, type InternalAxiosRequestConfig } from "axios";
import { useAuth } from "@/store/auth";

export const API_BASE = import.meta.env.VITE_API_URL || "/api/v1";

export const api = axios.create({ baseURL: API_BASE, withCredentials: true, timeout: 30000 });

api.interceptors.request.use((config) => {
  const token = useAuth.getState().access;
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

let refreshing: Promise<string | null> | null = null;

export async function refreshSession(): Promise<string | null> {
  refreshing ??= axios
    .post(`${API_BASE}/auth/refresh/`, null, { withCredentials: true })
    .then((r) => {
      useAuth.getState().setSession(r.data.access, r.data.user);
      return r.data.access as string;
    })
    .catch(() => {
      useAuth.getState().clear();
      return null;
    })
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

api.interceptors.response.use(undefined, async (error: AxiosError) => {
  const cfg = error.config as (InternalAxiosRequestConfig & { _retried?: boolean }) | undefined;
  if (error.response?.status === 401 && cfg && !cfg._retried && !cfg.url?.includes("/auth/")) {
    cfg._retried = true;
    const token = await refreshSession();
    if (token) {
      cfg.headers.Authorization = `Bearer ${token}`;
      return api(cfg);
    }
  }
  return Promise.reject(error);
});

type ErrorBody = { error?: { code?: string; message?: string; fields?: Record<string, string[]> } };

export function errorMessage(err: unknown, fallback = "Something went wrong. Try again."): string {
  const e = err as AxiosError<ErrorBody>;
  if (e?.response?.status === 429) return "Too many requests. Wait a moment and try again.";
  return e?.response?.data?.error?.message || (e?.message === "Network Error" ? "Can't reach ScamGuard right now." : fallback);
}

export function fieldErrors(err: unknown): Record<string, string> {
  const f = (err as AxiosError<ErrorBody>)?.response?.data?.error?.fields || {};
  return Object.fromEntries(Object.entries(f).map(([k, v]) => [k, v[0]]));
}

/** Convert absolute DRF pagination links into paths relative to the API base. */
export const relativeNext = (url: string | null) => (url ? url.replace(/^.*?\/api\/v1/, "") : null);
