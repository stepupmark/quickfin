import { get, getPaginated, post } from "@/lib/api/client";
import type { JournalEntry, VoucherType } from "@/lib/api/models";
import type { ListParams } from "@/lib/api/types";

export interface JournalLinePayload {
  account: string;
  debit?: string;
  credit?: string;
  description?: string;
}

export interface CreateJournalEntryPayload {
  entry_date: string;
  voucher_type?: VoucherType;
  narration?: string;
  reference?: string;
  post?: boolean;
  posting_date?: string;
  lines: JournalLinePayload[];
}

export interface ReverseEntryPayload {
  reversal_date?: string;
  narration?: string;
}

export const journalApi = {
  list: (params?: ListParams) => getPaginated<JournalEntry>("/ledger/journal-entries/", params),

  retrieve: (id: string) => get<JournalEntry>(`/ledger/journal-entries/${id}/`),

  create: (payload: CreateJournalEntryPayload) =>
    post<JournalEntry>("/ledger/journal-entries/", payload),

  /** Promote a draft to POSTED. One-way. */
  postEntry: (id: string) => post<JournalEntry>(`/ledger/journal-entries/${id}/post/`, {}),

  /** Post a mirror image; the original is never modified. */
  reverse: (id: string, payload: ReverseEntryPayload = {}) =>
    post<JournalEntry>(`/ledger/journal-entries/${id}/reverse/`, payload),
};
