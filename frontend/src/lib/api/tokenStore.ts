/**
 * Where the session lives.
 *
 * The access token is deliberately kept in memory only — it is short-lived and
 * a page reload simply triggers a silent refresh. The long-lived refresh token
 * and the chosen organisation are persisted so the session survives a reload,
 * and so every request can carry `X-Organization-Id` (the tenant is not in the
 * JWT).
 */

const REFRESH_KEY = "quickfin.refresh";
const ORG_KEY = "quickfin.org";

let accessToken: string | null = null;

type Listener = () => void;
const unauthorizedListeners = new Set<Listener>();

function read(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function write(key: string, value: string | null): void {
  try {
    if (value === null) window.localStorage.removeItem(key);
    else window.localStorage.setItem(key, value);
  } catch {
    /* storage may be unavailable (private mode); degrade to in-memory only */
  }
}

export const tokenStore = {
  getAccessToken(): string | null {
    return accessToken;
  },

  setAccessToken(token: string | null): void {
    accessToken = token;
  },

  getRefreshToken(): string | null {
    return read(REFRESH_KEY);
  },

  setRefreshToken(token: string | null): void {
    write(REFRESH_KEY, token);
  },

  setTokens(access: string, refresh?: string | null): void {
    accessToken = access;
    if (refresh !== undefined) write(REFRESH_KEY, refresh);
  },

  getOrganizationId(): string | null {
    return read(ORG_KEY);
  },

  setOrganizationId(id: string | null): void {
    write(ORG_KEY, id);
  },

  hasSession(): boolean {
    return Boolean(accessToken || read(REFRESH_KEY));
  },

  clear(): void {
    accessToken = null;
    write(REFRESH_KEY, null);
    // The chosen organisation is intentionally kept: on re-login the user lands
    // back in the same company.
  },

  /** Fire when the session can no longer be renewed, so the UI can redirect. */
  emitUnauthorized(): void {
    unauthorizedListeners.forEach((listener) => listener());
  },

  onUnauthorized(listener: Listener): () => void {
    unauthorizedListeners.add(listener);
    return () => unauthorizedListeners.delete(listener);
  },
};
