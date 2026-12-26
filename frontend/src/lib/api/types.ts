/** Shared API transport types. */

/** The envelope every paginated list endpoint returns. */
export interface Paginated<T> {
  count: number;
  num_pages: number;
  page: number;
  page_size: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

/** The envelope every error response returns. */
export interface ErrorEnvelope {
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown> | null;
  };
}

export interface ListParams {
  page?: number;
  page_size?: number;
  search?: string;
  ordering?: string;
  [key: string]: string | number | boolean | undefined;
}

/** One organisation the caller is a member of, as returned by /auth/me/. */
export interface MembershipSummary {
  id: string;
  organization: string;
  organization_name: string;
  organization_type?: string;
  base_currency?: string;
  state_code?: string | null;
  role: string;
  is_active: boolean;
  joined_at?: string;
  created_at?: string;
}

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  phone?: string;
  is_active: boolean;
  is_staff?: boolean;
  default_organization: string | null;
  last_login?: string | null;
  created_at?: string;
}

/** POST /auth/register/, /auth/token/ */
export interface AuthTokenResponse {
  access: string;
  refresh: string;
  user: AuthUser;
  organizations: MembershipSummary[];
}

/** GET /auth/me/ */
export interface MeResponse {
  user: AuthUser;
  organizations: MembershipSummary[];
  active_organization: string | null;
}
