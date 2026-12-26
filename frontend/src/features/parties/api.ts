import { del, get, getPaginated, listAll, patch, post } from "@/lib/api/client";
import type { Customer, Supplier } from "@/lib/api/models";
import type { ListParams } from "@/lib/api/types";

export interface PartyPayload {
  name?: string;
  legal_name?: string;
  gstin?: string;
  pan?: string;
  state_code?: string;
  billing_address?: string;
  shipping_address?: string;
  email?: string;
  phone?: string;
  credit_days?: number;
  opening_balance?: string;
  notes?: string;
  is_active?: boolean;
  receivable_account?: string | null;
  payable_account?: string | null;
}

function partyApi<T>(base: string) {
  return {
    list: (params?: ListParams) => getPaginated<T>(base, params),
    all: () => listAll<T>(base, { is_active: true }),
    retrieve: (id: string) => get<T>(`${base}${id}/`),
    create: (payload: PartyPayload) => post<T>(base, payload),
    update: (id: string, payload: PartyPayload) => patch<T>(`${base}${id}/`, payload),
    /** Soft delete — the row survives so posted documents keep resolving it. */
    deactivate: (id: string) => del<void>(`${base}${id}/`),
  };
}

export const customersApi = partyApi<Customer>("/parties/customers/");
export const suppliersApi = partyApi<Supplier>("/parties/suppliers/");
