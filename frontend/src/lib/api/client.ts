import axios, {
  AxiosHeaders,
  type AxiosError,
  type AxiosInstance,
  type AxiosRequestConfig,
  type InternalAxiosRequestConfig,
} from "axios";

import { ApiError } from "@/lib/errors";
import { newIdempotencyKey } from "@/lib/idempotency";

import { tokenStore } from "./tokenStore";
import type { ListParams, Paginated } from "./types";

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export const http: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  headers: { Accept: "application/json" },
  // The backend is JSON-only; let non-2xx statuses reach the interceptor.
  validateStatus: (status) => status >= 200 && status < 300,
});

const MUTATING_METHODS = new Set(["post", "put", "patch", "delete"]);

/* --- Request: attach identity, tenant and idempotency --------------------- */

http.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const headers = AxiosHeaders.from(config.headers);

  const token = tokenStore.getAccessToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const organizationId = tokenStore.getOrganizationId();
  if (organizationId && !headers.has("X-Organization-Id")) {
    headers.set("X-Organization-Id", organizationId);
  }

  const method = (config.method ?? "get").toLowerCase();
  if (MUTATING_METHODS.has(method) && !headers.has("Idempotency-Key")) {
    headers.set("Idempotency-Key", newIdempotencyKey());
  }

  config.headers = headers;
  return config;
});

/* --- Response: unwrap the error envelope, refresh once on 401 ------------- */

function normalizeError(error: AxiosError): ApiError {
  const response = error?.response;
  const data = response?.data as { error?: { code?: string; message?: string; details?: unknown } } | undefined;

  if (data && typeof data === "object" && data.error && typeof data.error === "object") {
    return new ApiError(
      {
        code: data.error.code ?? "error",
        message: data.error.message ?? "Request failed.",
        details: (data.error.details as Record<string, unknown> | null) ?? null,
      },
      response?.status ?? 0,
    );
  }

  const status = response?.status ?? 0;
  return new ApiError(
    {
      code: status ? `http_${status}` : "network_error",
      message: status
        ? `Request failed (${status}).`
        : "Cannot reach the server. Is the Django backend running on port 8000?",
    },
    status,
  );
}

let refreshInFlight: Promise<string> | null = null;

async function refreshAccessToken(): Promise<string> {
  const refresh = tokenStore.getRefreshToken();
  if (!refresh) throw new Error("no_refresh_token");

  // Use a bare axios call: this must not recurse through our own interceptors.
  // The endpoint ROTATES the refresh token and blacklists the old one, so the
  // rotated pair must be stored or the next refresh will 401.
  const response = await axios.post(`${API_BASE_URL}/auth/token/refresh/`, { refresh });
  const access = response.data?.access as string | undefined;
  const rotatedRefresh = response.data?.refresh as string | undefined;
  if (!access) throw new Error("refresh_failed");
  tokenStore.setTokens(access, rotatedRefresh ?? refresh);
  return access;
}

http.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const original = error?.config as (AxiosRequestConfig & { _retry?: boolean }) | undefined;
    const status = error?.response?.status;
    const code = (error?.response?.data as { error?: { code?: string } } | undefined)?.error?.code;

    const isAuthFailure =
      status === 401 &&
      (!code || code === "token_not_valid" || code === "not_authenticated" || code === "authorization_failed");

    if (isAuthFailure && original && !original._retry && tokenStore.getRefreshToken()) {
      original._retry = true;
      try {
        refreshInFlight = refreshInFlight ?? refreshAccessToken();
        const access = await refreshInFlight;
        refreshInFlight = null;

        const headers = AxiosHeaders.from(original.headers as AxiosHeaders);
        headers.set("Authorization", `Bearer ${access}`);
        original.headers = headers;
        return http.request(original);
      } catch {
        refreshInFlight = null;
        tokenStore.clear();
        tokenStore.emitUnauthorized();
        return Promise.reject(normalizeError(error));
      }
    }

    if (status === 401) {
      tokenStore.clear();
      tokenStore.emitUnauthorized();
    }

    return Promise.reject(normalizeError(error));
  },
);

/* --- Thin, typed helpers -------------------------------------------------- */

export async function get<T>(url: string, config?: AxiosRequestConfig): Promise<T> {
  const response = await http.get<T>(url, config);
  return response.data;
}

export async function post<T>(url: string, body?: unknown, config?: AxiosRequestConfig): Promise<T> {
  const response = await http.post<T>(url, body, config);
  return response.data;
}

export async function patch<T>(url: string, body?: unknown, config?: AxiosRequestConfig): Promise<T> {
  const response = await http.patch<T>(url, body, config);
  return response.data;
}

export async function put<T>(url: string, body?: unknown, config?: AxiosRequestConfig): Promise<T> {
  const response = await http.put<T>(url, body, config);
  return response.data;
}

export async function del<T = void>(url: string, config?: AxiosRequestConfig): Promise<T> {
  const response = await http.delete<T>(url, config);
  return response.data;
}

/** Strip undefined/empty params so the query string stays clean. */
function cleanParams(params?: ListParams): Record<string, string | number | boolean> {
  const out: Record<string, string | number | boolean> = {};
  if (!params) return out;
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    out[key] = value;
  }
  return out;
}

export async function getPaginated<T>(url: string, params?: ListParams): Promise<Paginated<T>> {
  return get<Paginated<T>>(url, { params: cleanParams(params) });
}

/**
 * Fetch a list that may or may not be paginated.
 * `/organizations/` returns a bare array; members, accounts, parties etc. return
 * the pagination envelope. Callers that just want "everything" should not care.
 */
export async function listAll<T>(url: string, params?: ListParams): Promise<T[]> {
  const data = await get<Paginated<T> | T[]>(url, {
    params: cleanParams({ page_size: 500, ...params }),
  });
  if (Array.isArray(data)) return data;
  if (data && Array.isArray((data as Paginated<T>).results)) return (data as Paginated<T>).results;
  return [];
}

/* --- Binary documents (invoice/bill/document PDFs) ------------------------ */

async function fetchBlob(url: string): Promise<Blob> {
  const response = await http.get(url, { responseType: "blob" });
  return response.data as Blob;
}

/** Open a PDF action in a new tab. Fetched with auth headers, then blob-URL'd. */
export async function openDocument(url: string): Promise<void> {
  const blob = await fetchBlob(url);
  const objectUrl = URL.createObjectURL(blob);
  window.open(objectUrl, "_blank", "noopener,noreferrer");
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 60_000);
}

/** Download a PDF to disk with a sensible filename. */
export async function downloadDocument(url: string, filename: string): Promise<void> {
  const blob = await fetchBlob(url);
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 10_000);
}
