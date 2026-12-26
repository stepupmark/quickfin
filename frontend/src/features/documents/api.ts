import { del, getPaginated, get, patch, post } from "@/lib/api/client";
import type { ListParams } from "@/lib/api/types";

/** A line as the client sends it; totals are always computed server-side. */
export interface DocumentLinePayload {
  item_name: string;
  quantity?: string;
  uom?: string;
  unit_price?: string;
  discount?: string;
  tax_rate?: string | null;
  hsn_code?: string;
  /** Sales-side account override. */
  revenue_account?: string | null;
  /** Purchase-side account override. */
  expense_account?: string | null;
  description?: string;
}

/** The union of every writable document header field (sales + purchases). */
export interface DocumentPayload {
  document_date?: string;
  due_date?: string | null;
  place_of_supply?: string;
  reference?: string;
  narration?: string;
  terms?: string;
  // sales
  customer?: string;
  against_invoice?: string | null;
  // purchases
  supplier?: string;
  supplier_bill_no?: string;
  supplier_bill_date?: string | null;
  itc_eligible?: boolean;
  reverse_charge?: boolean;
  against_bill?: string | null;
  lines?: DocumentLinePayload[];
}

export interface DocumentActionBody {
  posting_date?: string;
  reversal_date?: string;
}

/**
 * Invoices, credit notes, bills and debit notes share one lifecycle and one
 * set of endpoints. This factory encodes that once.
 */
export function createDocumentApi<T>(base: string) {
  return {
    list: (params?: ListParams) => getPaginated<T>(base, params),
    retrieve: (id: string) => get<T>(`${base}${id}/`),
    create: (payload: DocumentPayload) => post<T>(base, payload),
    /** Only a DRAFT may be edited. */
    update: (id: string, payload: DocumentPayload) => patch<T>(`${base}${id}/`, payload),
    /** Only a DRAFT may be deleted. */
    remove: (id: string) => del<void>(`${base}${id}/`),
    post: (id: string, body: DocumentActionBody = {}) => post<T>(`${base}${id}/post/`, body),
    void: (id: string, body: DocumentActionBody = {}) => post<T>(`${base}${id}/void/`, body),
    /** The PDF endpoint, fetched through the authenticated transport. */
    pdfPath: (id: string) => `${base}${id}/pdf/`,
  };
}
