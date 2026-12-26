import { del, getPaginated, patch, post } from "@/lib/api/client";
import type { MembershipSummary } from "@/lib/api/types";
import type { ListParams } from "@/lib/api/types";

export interface AddMemberPayload {
  email: string;
  role: string;
  full_name?: string;
  /**
   * Temporary password for a brand-new account (§24.2). At least 8 characters.
   * The API sends no invitation email, so the admin hands this over out of band;
   * ignored by the server when the email already has an account. Omit it and a
   * new account gets a random, unknowable password the member cannot sign in with.
   */
  password?: string;
}

export const membersApi = {
  list: (params?: ListParams) => getPaginated<MembershipSummary>("/members/", params),

  add: (payload: AddMemberPayload) => post<MembershipSummary>("/members/", payload),

  /** `role` is required by the API on every update. */
  changeRole: (id: string, role: string) => patch<MembershipSummary>(`/members/${id}/`, { role }),

  /** Deactivates the membership; the row survives for the audit trail. */
  remove: (id: string) => del<void>(`/members/${id}/`),
};
