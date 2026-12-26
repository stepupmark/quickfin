import { useQueryClient } from "@tanstack/react-query";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { tokenStore } from "@/lib/api/tokenStore";
import type { AuthUser, MembershipSummary } from "@/lib/api/types";
import { canWrite as roleCanWrite, isAdmin as roleIsAdmin, type Role } from "@/lib/permissions";

import { authApi, type LoginPayload, type RegisterPayload } from "./api";

type AuthStatus = "loading" | "authenticated" | "unauthenticated";

export interface AuthContextValue {
  status: AuthStatus;
  user: AuthUser | null;
  memberships: MembershipSummary[];
  activeOrganizationId: string | null;
  activeMembership: MembershipSummary | null;
  /** The caller's role within the active organisation. */
  role: Role | null;
  canWrite: boolean;
  isAdmin: boolean;
  login: (payload: LoginPayload) => Promise<void>;
  register: (payload: RegisterPayload) => Promise<void>;
  logout: () => Promise<void>;
  switchOrganization: (organizationId: string) => Promise<void>;
  reload: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function pickActiveOrganization(
  memberships: MembershipSummary[],
  preferred: string | null,
  fallback: string | null,
): string | null {
  const ids = memberships.map((membership) => membership.organization);
  if (preferred && ids.includes(preferred)) return preferred;
  if (fallback && ids.includes(fallback)) return fallback;
  return memberships[0]?.organization ?? null;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();

  const [status, setStatus] = useState<AuthStatus>("loading");
  const [user, setUser] = useState<AuthUser | null>(null);
  const [memberships, setMemberships] = useState<MembershipSummary[]>([]);
  const [activeOrganizationId, setActiveOrganizationId] = useState<string | null>(null);

  const applySession = useCallback(
    (nextUser: AuthUser, organizations: MembershipSummary[], preferredOrgId: string | null) => {
      const active = pickActiveOrganization(organizations, preferredOrgId, nextUser.default_organization);
      tokenStore.setOrganizationId(active);
      setUser(nextUser);
      setMemberships(organizations);
      setActiveOrganizationId(active);
      setStatus("authenticated");
    },
    [],
  );

  const clearSession = useCallback(() => {
    setUser(null);
    setMemberships([]);
    setActiveOrganizationId(null);
    setStatus("unauthenticated");
    queryClient.clear();
  }, [queryClient]);

  /* Bootstrap: on load, if a refresh token survives, rehydrate via /auth/me/.
     The axios interceptor transparently refreshes the access token on 401. */
  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      if (!tokenStore.hasSession()) {
        setStatus("unauthenticated");
        return;
      }
      try {
        const me = await authApi.me();
        if (cancelled) return;
        applySession(me.user, me.organizations, tokenStore.getOrganizationId());
      } catch {
        if (cancelled) return;
        tokenStore.clear();
        setStatus("unauthenticated");
      }
    }

    void bootstrap();
    return () => {
      cancelled = true;
    };
  }, [applySession]);

  /* The transport layer tells us when a session can no longer be renewed. */
  useEffect(() => tokenStore.onUnauthorized(() => clearSession()), [clearSession]);

  const login = useCallback(
    async (payload: LoginPayload) => {
      // Drop any stale access token so the request is unambiguous.
      tokenStore.setAccessToken(null);
      const response = await authApi.login(payload);
      tokenStore.setTokens(response.access, response.refresh);
      applySession(response.user, response.organizations, tokenStore.getOrganizationId());
    },
    [applySession],
  );

  const register = useCallback(
    async (payload: RegisterPayload) => {
      tokenStore.setAccessToken(null);
      const response = await authApi.register(payload);
      tokenStore.setTokens(response.access, response.refresh);
      applySession(response.user, response.organizations, tokenStore.getOrganizationId());
    },
    [applySession],
  );

  const logout = useCallback(async () => {
    const refresh = tokenStore.getRefreshToken();
    try {
      if (refresh) await authApi.logout(refresh);
    } catch {
      /* Logging out locally must succeed even if the server call does not. */
    }
    tokenStore.clear();
    clearSession();
  }, [clearSession]);

  const switchOrganization = useCallback(
    async (organizationId: string) => {
      await authApi.switchOrganization(organizationId);
      tokenStore.setOrganizationId(organizationId);
      setActiveOrganizationId(organizationId);
      // Every cached list belongs to the previous tenant: burn it all.
      queryClient.clear();
    },
    [queryClient],
  );

  const reload = useCallback(async () => {
    const me = await authApi.me();
    applySession(me.user, me.organizations, tokenStore.getOrganizationId());
  }, [applySession]);

  const activeMembership = useMemo(
    () => memberships.find((membership) => membership.organization === activeOrganizationId) ?? null,
    [memberships, activeOrganizationId],
  );

  const role = (activeMembership?.role as Role | undefined) ?? null;

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      user,
      memberships,
      activeOrganizationId,
      activeMembership,
      role,
      canWrite: roleCanWrite(role),
      isAdmin: roleIsAdmin(role),
      login,
      register,
      logout,
      switchOrganization,
      reload,
    }),
    [
      status,
      user,
      memberships,
      activeOrganizationId,
      activeMembership,
      role,
      login,
      register,
      logout,
      switchOrganization,
      reload,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside <AuthProvider>");
  return context;
}
