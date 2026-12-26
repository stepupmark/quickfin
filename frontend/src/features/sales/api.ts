import { post } from "@/lib/api/client";
import type { CreditNote, SalesInvoice } from "@/lib/api/models";

import { createDocumentApi, type DocumentPayload } from "../documents/api";

const invoiceApi = createDocumentApi<SalesInvoice>("/sales/invoices/");
const creditNoteApi = createDocumentApi<CreditNote>("/sales/credit-notes/");

export const salesInvoicesApi = {
  ...invoiceApi,
  /** Create a credit note pre-linked to this invoice. */
  raiseCreditNote: (id: string, payload: DocumentPayload) =>
    post<CreditNote>(`/sales/invoices/${id}/credit-note/`, payload),
};

export const creditNotesApi = creditNoteApi;
