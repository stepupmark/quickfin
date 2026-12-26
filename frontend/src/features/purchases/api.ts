import { post } from "@/lib/api/client";
import type { DebitNote, PurchaseBill } from "@/lib/api/models";

import { createDocumentApi, type DocumentPayload } from "../documents/api";

const billApi = createDocumentApi<PurchaseBill>("/purchases/bills/");
const debitNoteApi = createDocumentApi<DebitNote>("/purchases/debit-notes/");

export const purchaseBillsApi = {
  ...billApi,
  /** Create a debit note pre-linked to this bill. */
  raiseDebitNote: (id: string, payload: DocumentPayload) =>
    post<DebitNote>(`/purchases/bills/${id}/debit-note/`, payload),
};

export const debitNotesApi = debitNoteApi;
