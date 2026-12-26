import { del, get, getPaginated, listAll, patch, post } from "@/lib/api/client";
import type { Account, AccountType, SeedAccountsResponse } from "@/lib/api/models";
import type { ListParams } from "@/lib/api/types";

export interface AccountPayload {
  code?: string;
  name?: string;
  account_type?: AccountType;
  parent?: string | null;
  is_group?: boolean;
  is_active?: boolean;
  system_key?: string;
  description?: string;
  currency?: string;
}

export const accountsApi = {
  list: (params?: ListParams) => getPaginated<Account>("/ledger/accounts/", params),

  /** Used to populate pickers. `postable` restricts to leaf accounts. */
  all: (params?: ListParams) => listAll<Account>("/ledger/accounts/", params),

  postable: () => listAll<Account>("/ledger/accounts/", { is_group: false, is_active: true }),

  retrieve: (id: string) => get<Account>(`/ledger/accounts/${id}/`),

  create: (payload: AccountPayload) => post<Account>("/ledger/accounts/", payload),

  update: (id: string, payload: AccountPayload) => patch<Account>(`/ledger/accounts/${id}/`, payload),

  /** Soft delete — the account is deactivated and can no longer be posted to. */
  deactivate: (id: string) => del<void>(`/ledger/accounts/${id}/`),

  seedDefaults: () => post<SeedAccountsResponse>("/ledger/accounts/seed-defaults/", {}),
};
