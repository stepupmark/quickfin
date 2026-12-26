import { useQuery } from "@tanstack/react-query";
import { useMemo, type ComponentType } from "react";

import { CustomerSelect, SupplierSelect, type PartySelectProps } from "@/components/common/selects";
import { taxRatesApi } from "@/features/gst/api";
import { debitNotesApi, purchaseBillsApi } from "@/features/purchases/api";
import { creditNotesApi, salesInvoicesApi } from "@/features/sales/api";
import type { DocumentBase, SupplyType, TaxRate } from "@/lib/api/models";
import { qk } from "@/lib/api/queryKeys";
import type { ListParams, Paginated } from "@/lib/api/types";
import { Decimal, toDecimal } from "@/lib/money";

import type { DocumentActionBody, DocumentLinePayload, DocumentPayload } from "./api";

/* --- Identity ------------------------------------------------------------- */

/** The four sibling documents that share one lifecycle and one screen set. */
export type DocumentKind = "sales-invoice" | "credit-note" | "purchase-bill" | "debit-note";

/** The list cache root each kind invalidates and reads from. */
export type DocumentQueryRoot = "sales-invoices" | "credit-notes" | "purchase-bills" | "debit-notes";

/**
 * The read shape the shared screens need. Every concrete document (invoice,
 * credit note, bill, debit note) widens `DocumentBase` with party fields; this
 * captures the union of those optional extras so one component can render all.
 */
export interface DocumentView extends DocumentBase {
  // sales parties
  customer?: string;
  customer_name?: string;
  customer_gstin?: string;
  // purchase parties
  supplier?: string;
  supplier_name?: string;
  supplier_gstin?: string;
  supplier_bill_no?: string;
  supplier_bill_date?: string | null;
  itc_eligible?: boolean;
  reverse_charge?: boolean;
  // cross-links
  against_invoice?: string | null;
  against_invoice_number?: string | null;
  against_bill?: string | null;
  against_bill_number?: string | null;
}

/** The lifecycle surface every document API exposes (see documents/api.ts). */
export interface DocumentApi {
  list: (params?: ListParams) => Promise<Paginated<DocumentView>>;
  retrieve: (id: string) => Promise<DocumentView>;
  create: (payload: DocumentPayload) => Promise<DocumentView>;
  update: (id: string, payload: DocumentPayload) => Promise<DocumentView>;
  remove: (id: string) => Promise<void>;
  post: (id: string, body?: DocumentActionBody) => Promise<DocumentView>;
  void: (id: string, body?: DocumentActionBody) => Promise<DocumentView>;
  pdfPath: (id: string) => string;
}

/** A source of parent documents a credit/debit note may be linked against. */
export interface DocumentLinkSource {
  label: string;
  queryKey: readonly unknown[];
  list: () => Promise<Paginated<DocumentView>>;
}

/** Everything the shared screens need to know about one document kind. */
export interface DocumentKindConfig {
  key: DocumentKind;
  api: DocumentApi;
  queryKeyRoot: DocumentQueryRoot;
  /** Plural page title, e.g. "Sales invoices". */
  title: string;
  /** Lower-case singular used for buttons, e.g. "sales invoice". */
  singular: string;
  eyebrow: string;
  description: string;
  partyLabel: "Customer" | "Supplier";
  partySelect: ComponentType<PartySelectProps>;
  /** Header label for the document number, e.g. "Invoice no.". */
  numberLabel: string;
  /** True for sales-side documents (invoice, credit note). */
  isSales: boolean;
  basePath: string;
  /** The counterpart list this kind links back to. */
  relatedLabel?: string;
  relatedPath?: string;
  /** The "Raise credit note" / "Raise debit note" action on a posted document. */
  raise?: { actionLabel: string; createPath: string; targetKind: DocumentKind };
  /** Where a credit/debit note links against an existing parent document. */
  linkFrom?: DocumentLinkSource;
}

export const DOCUMENT_KINDS: Record<DocumentKind, DocumentKindConfig> = {
  "sales-invoice": {
    key: "sales-invoice",
    api: salesInvoicesApi,
    queryKeyRoot: "sales-invoices",
    title: "Sales invoices",
    singular: "sales invoice",
    eyebrow: "Sales",
    description: "Tax invoices raised on customers. Posting them writes the receivable and the GST ledgers.",
    partyLabel: "Customer",
    partySelect: CustomerSelect,
    numberLabel: "Invoice no.",
    isSales: true,
    basePath: "/sales/invoices",
    relatedLabel: "Credit notes",
    relatedPath: "/sales/credit-notes",
    raise: {
      actionLabel: "Raise credit note",
      createPath: "/sales/credit-notes/new",
      targetKind: "credit-note",
    },
  },
  "credit-note": {
    key: "credit-note",
    api: creditNotesApi,
    queryKeyRoot: "credit-notes",
    title: "Credit notes",
    singular: "credit note",
    eyebrow: "Sales",
    description: "Credit notes reduce what a customer owes — sales returns, rate corrections or post-sale discounts.",
    partyLabel: "Customer",
    partySelect: CustomerSelect,
    numberLabel: "Credit note no.",
    isSales: true,
    basePath: "/sales/credit-notes",
    relatedLabel: "Sales invoices",
    relatedPath: "/sales/invoices",
    linkFrom: {
      label: "Against invoice",
      queryKey: qk.salesInvoices.list({ page_size: 100 }),
      list: () => salesInvoicesApi.list({ page_size: 100 }),
    },
  },
  "purchase-bill": {
    key: "purchase-bill",
    api: purchaseBillsApi,
    queryKeyRoot: "purchase-bills",
    title: "Purchase bills",
    singular: "purchase bill",
    eyebrow: "Purchases",
    description: "Vendor bills recorded against suppliers. Posting them writes the payable and, where eligible, the input tax credit.",
    partyLabel: "Supplier",
    partySelect: SupplierSelect,
    numberLabel: "Bill no.",
    isSales: false,
    basePath: "/purchases/bills",
    relatedLabel: "Debit notes",
    relatedPath: "/purchases/debit-notes",
    raise: {
      actionLabel: "Raise debit note",
      createPath: "/purchases/debit-notes/new",
      targetKind: "debit-note",
    },
  },
  "debit-note": {
    key: "debit-note",
    api: debitNotesApi,
    queryKeyRoot: "debit-notes",
    title: "Debit notes",
    singular: "debit note",
    eyebrow: "Purchases",
    description: "Debit notes reduce what is owed to a supplier — purchase returns, rate corrections or settlements.",
    partyLabel: "Supplier",
    partySelect: SupplierSelect,
    numberLabel: "Debit note no.",
    isSales: false,
    basePath: "/purchases/debit-notes",
    relatedLabel: "Purchase bills",
    relatedPath: "/purchases/bills",
    linkFrom: {
      label: "Against bill",
      queryKey: qk.purchaseBills.list({ page_size: 100 }),
      list: () => purchaseBillsApi.list({ page_size: 100 }),
    },
  },
};

/** TanStack cache keys for a kind's list and detail queries. */
export const DOCUMENT_QUERY_KEYS: Record<
  DocumentQueryRoot,
  { list: (params?: ListParams) => readonly unknown[]; detail: (id: string) => readonly unknown[] }
> = {
  "sales-invoices": qk.salesInvoices,
  "credit-notes": qk.creditNotes,
  "purchase-bills": qk.purchaseBills,
  "debit-notes": qk.debitNotes,
};

/* --- Preview maths (decimal strings, never floats) ------------------------- */

export interface DocumentPreview {
  taxable: Decimal;
  cgst: Decimal;
  sgst: Decimal;
  igst: Decimal;
  cess: Decimal;
  taxTotal: Decimal;
  grandTotal: Decimal;
}

/** taxable value = quantity × unit price − discount. */
export function lineTaxableValue(line: DocumentLinePayload): Decimal {
  const gross = toDecimal(line.quantity).times(toDecimal(line.unit_price));
  return gross.minus(toDecimal(line.discount));
}

/** tax = taxable × total rate. Used for the per-line preview column. */
export function lineTaxPreview(line: DocumentLinePayload, rate?: TaxRate): Decimal {
  if (!rate) return new Decimal(0);
  return lineTaxableValue(line).times(toDecimal(rate.total_rate)).dividedBy(100);
}

/**
 * A full document preview. The tax is split into CGST/SGST (intra-state) or
 * IGST (inter-state) exactly as the server will. This is a client-side
 * approximation for reassurance — the server recomputes and owns the totals.
 */
export function previewDocument(
  lines: DocumentLinePayload[],
  rateMap: Map<string, TaxRate>,
  supplyType: SupplyType,
): DocumentPreview {
  let taxable = new Decimal(0);
  let cgst = new Decimal(0);
  let sgst = new Decimal(0);
  let igst = new Decimal(0);
  let cess = new Decimal(0);

  for (const line of lines) {
    const lineTaxable = lineTaxableValue(line);
    taxable = taxable.plus(lineTaxable);

    const rate = line.tax_rate ? rateMap.get(line.tax_rate) : undefined;
    if (!rate) continue;

    if (supplyType === "INTRA_STATE") {
      cgst = cgst.plus(lineTaxable.times(toDecimal(rate.cgst_rate)).dividedBy(100));
      sgst = sgst.plus(lineTaxable.times(toDecimal(rate.sgst_rate)).dividedBy(100));
    } else {
      igst = igst.plus(lineTaxable.times(toDecimal(rate.igst_rate)).dividedBy(100));
    }
    cess = cess.plus(lineTaxable.times(toDecimal(rate.cess_rate)).dividedBy(100));
  }

  const taxTotal = cgst.plus(sgst).plus(igst).plus(cess);
  return { taxable, cgst, sgst, igst, cess, taxTotal, grandTotal: taxable.plus(taxTotal) };
}

/* --- Shared tax-rate lookup ------------------------------------------------ */

/** Load every active tax rate once and index it by id for previews. */
export function useTaxRateMap(): Map<string, TaxRate> {
  const query = useQuery({
    queryKey: qk.taxRates.all(),
    queryFn: () => taxRatesApi.all(),
    staleTime: 5 * 60_000,
  });
  return useMemo(() => new Map((query.data ?? []).map((rate) => [rate.id, rate])), [query.data]);
}
