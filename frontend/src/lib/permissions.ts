/**
 * The five roles and the two groupings the API gates on (guide \u00a716).
 *   everyone can read; WRITE_ROLES may change the books; ADMIN_ROLES may
 *   administer the organisation (members, period locking, GST masters).
 */
export const ROLES = [
  "SUPER_ADMIN",
  "CA_ACCOUNTANT",
  "BUSINESS_OWNER",
  "AUDITOR",
  "VIEWER",
] as const;

export type Role = (typeof ROLES)[number];

export const WRITE_ROLES: readonly Role[] = ["SUPER_ADMIN", "CA_ACCOUNTANT", "BUSINESS_OWNER"];
export const ADMIN_ROLES: readonly Role[] = ["SUPER_ADMIN", "CA_ACCOUNTANT"];

export const ROLE_LABELS: Record<Role, string> = {
  SUPER_ADMIN: "Super Admin",
  CA_ACCOUNTANT: "CA / Accountant",
  BUSINESS_OWNER: "Business Owner",
  AUDITOR: "Auditor",
  VIEWER: "Viewer",
};

export const ROLE_DESCRIPTIONS: Record<Role, string> = {
  SUPER_ADMIN: "Full control of the company, its members and its books.",
  CA_ACCOUNTANT: "Can keep the books and administer the company.",
  BUSINESS_OWNER: "Can keep the books, but not administer members.",
  AUDITOR: "Read-only access to everything, including the audit trail.",
  VIEWER: "Read-only access to the books and reports.",
};

export function canWrite(role: Role | null | undefined): boolean {
  return !!role && WRITE_ROLES.includes(role);
}

export function isAdmin(role: Role | null | undefined): boolean {
  return !!role && ADMIN_ROLES.includes(role);
}

export function roleLabel(role: Role | string | null | undefined): string {
  if (!role) return "\u2014";
  return ROLE_LABELS[role as Role] ?? role;
}
