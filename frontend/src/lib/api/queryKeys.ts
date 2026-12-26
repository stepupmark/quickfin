import type { ListParams } from "./types";

/**
 * Every cache key in the app. Keeping them in one place means a mutation in one
 * feature can invalidate exactly what another feature is showing.
 */
export const qk = {
  auth: {
    me: () => ["auth", "me"] as const,
  },
  organizations: {
    all: () => ["organizations"] as const,
    detail: (id: string) => ["organizations", "detail", id] as const,
  },
  members: {
    list: (params?: ListParams) => ["members", "list", params ?? {}] as const,
  },
  financialYears: {
    list: (params?: ListParams) => ["financial-years", "list", params ?? {}] as const,
    all: () => ["financial-years", "all"] as const,
  },
  accountingPeriods: {
    list: (params?: ListParams) => ["accounting-periods", "list", params ?? {}] as const,
  },
  accounts: {
    list: (params?: ListParams) => ["accounts", "list", params ?? {}] as const,
    all: () => ["accounts", "all"] as const,
    detail: (id: string) => ["accounts", "detail", id] as const,
  },
  journalEntries: {
    list: (params?: ListParams) => ["journal-entries", "list", params ?? {}] as const,
    detail: (id: string) => ["journal-entries", "detail", id] as const,
  },
  customers: {
    list: (params?: ListParams) => ["customers", "list", params ?? {}] as const,
    all: () => ["customers", "all"] as const,
    detail: (id: string) => ["customers", "detail", id] as const,
  },
  suppliers: {
    list: (params?: ListParams) => ["suppliers", "list", params ?? {}] as const,
    all: () => ["suppliers", "all"] as const,
    detail: (id: string) => ["suppliers", "detail", id] as const,
  },
  taxRates: {
    list: (params?: ListParams) => ["tax-rates", "list", params ?? {}] as const,
    all: () => ["tax-rates", "all"] as const,
  },
  hsnCodes: {
    list: (params?: ListParams) => ["hsn-codes", "list", params ?? {}] as const,
    all: () => ["hsn-codes", "all"] as const,
  },
  salesInvoices: {
    list: (params?: ListParams) => ["sales-invoices", "list", params ?? {}] as const,
    detail: (id: string) => ["sales-invoices", "detail", id] as const,
  },
  creditNotes: {
    list: (params?: ListParams) => ["credit-notes", "list", params ?? {}] as const,
    detail: (id: string) => ["credit-notes", "detail", id] as const,
  },
  purchaseBills: {
    list: (params?: ListParams) => ["purchase-bills", "list", params ?? {}] as const,
    detail: (id: string) => ["purchase-bills", "detail", id] as const,
  },
  debitNotes: {
    list: (params?: ListParams) => ["debit-notes", "list", params ?? {}] as const,
    detail: (id: string) => ["debit-notes", "detail", id] as const,
  },
  payments: {
    list: (params?: ListParams) => ["payments", "list", params ?? {}] as const,
    detail: (id: string) => ["payments", "detail", id] as const,
  },
  reports: {
    dayBook: (params?: ListParams) => ["reports", "day-book", params] as const,
    trialBalance: (params?: ListParams) => ["reports", "trial-balance", params] as const,
    generalLedger: (params?: ListParams) => ["reports", "general-ledger", params] as const,
    profitAndLoss: (params?: ListParams) => ["reports", "profit-loss", params] as const,
    balanceSheet: (params?: ListParams) => ["reports", "balance-sheet", params] as const,
    salesRegister: (params?: ListParams) => ["reports", "sales-register", params] as const,
    purchaseRegister: (params?: ListParams) => ["reports", "purchase-register", params] as const,
    receivablesAging: (params?: ListParams) => ["reports", "receivables-aging", params] as const,
    payablesAging: (params?: ListParams) => ["reports", "payables-aging", params] as const,
    partyStatement: (params?: ListParams) => ["reports", "party-statement", params] as const,
    gstSummary: (params?: ListParams) => ["reports", "gst-summary", params] as const,
    gstr1: (params?: ListParams) => ["reports", "gstr1", params] as const,
    gstr3b: (params?: ListParams) => ["reports", "gstr3b", params] as const,
  },
} as const;
