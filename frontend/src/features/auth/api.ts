import { get, post } from "@/lib/api/client";
import type { AuthTokenResponse, MeResponse } from "@/lib/api/types";

export interface LoginPayload {
  email: string;
  password: string;
}

export interface RegisterPayload {
  email: string;
  password: string;
  full_name: string;
  organization_name: string;
  organization_type?: "STANDALONE" | "CA_FIRM";
  state_code?: string;
  gstin?: string;
}

export interface SwitchOrganizationResponse {
  active_organization: string;
  role: string;
}

export interface ChangePasswordPayload {
  current_password: string;
  /** At least 8 characters; must pass Django's password validators. */
  new_password: string;
}

export const authApi = {
  /** Exchange email + password for a token pair. */
  login: (payload: LoginPayload) => post<AuthTokenResponse>("/auth/token/", payload),

  /** Create user + organisation + Super Admin membership atomically. */
  register: (payload: RegisterPayload) => post<AuthTokenResponse>("/auth/register/", payload),

  /** Current user, their organisations and the active one. */
  me: () => get<MeResponse>("/auth/me/"),

  /** Blacklist a refresh token. */
  logout: (refresh: string) => post<void>("/auth/logout/", { refresh }),

  /** Change the caller's default organisation. */
  switchOrganization: (organization: string) =>
    post<SwitchOrganizationResponse>("/auth/switch-organization/", { organization }),

  /** Replace the caller's own password (§23.7). Returns 204 No Content. */
  changePassword: (payload: ChangePasswordPayload) => post<void>("/auth/change-password/", payload),
};
