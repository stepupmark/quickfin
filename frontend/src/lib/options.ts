import type {
  AccountType,
  HsnCodeType,
  NormalBalance,
  OrganizationType,
  PaymentMode,
  PaymentType,
  PeriodStatus,
  SupplyType,
  VoucherType,
} from "@/lib/api/models";
import { ROLE_LABELS, ROLES } from "@/lib/permissions";

/** A `{ value, label }` pair understood by <Select> and every filter bar. */
export interface Option {
  value: string;
  label: string;
}

export const ACCOUNT_TYPE_OPTIONS: Option[] = [
  { value: "ASSET", label: "Asset" },
  { value: "LIABILITY", label: "Liability" },
  { value: "EQUITY", label: "Equity" },
  { value: "INCOME", label: "Income" },
  { value: "EXPENSE", label: "Expense" },
];

export const NORMAL_BALANCE_OPTIONS: Option[] = [
  { value: "DEBIT", label: "Debit" },
  { value: "CREDIT", label: "Credit" },
];

export const VOUCHER_TYPE_OPTIONS: Option[] = [
  { value: "JOURNAL", label: "Journal" },
  { value: "PAYMENT", label: "Payment" },
  { value: "RECEIPT", label: "Receipt" },
  { value: "SALES", label: "Sales" },
  { value: "PURCHASE", label: "Purchase" },
  { value: "CONTRA", label: "Contra" },
  { value: "OPENING", label: "Opening" },
];

export const PERIOD_STATUS_OPTIONS: Option[] = [
  { value: "OPEN", label: "Open" },
  { value: "SOFT_LOCKED", label: "Soft locked" },
  { value: "LOCKED", label: "Locked" },
  { value: "CLOSED", label: "Closed" },
];

export const ORGANIZATION_TYPE_OPTIONS: Option[] = [
  { value: "STANDALONE", label: "Standalone business" },
  { value: "CA_FIRM", label: "CA firm (manages client books)" },
];

export const PAYMENT_TYPE_OPTIONS: Option[] = [
  { value: "RECEIPT", label: "Receipt (money in)" },
  { value: "PAYMENT", label: "Payment (money out)" },
];

export const PAYMENT_MODE_OPTIONS: Option[] = [
  { value: "CASH", label: "Cash" },
  { value: "BANK", label: "Bank" },
  { value: "UPI", label: "UPI" },
  { value: "CHEQUE", label: "Cheque" },
  { value: "CARD", label: "Card" },
  { value: "OTHER", label: "Other" },
];

export const HSN_CODE_TYPE_OPTIONS: Option[] = [
  { value: "GOODS", label: "Goods (HSN)" },
  { value: "SERVICE", label: "Service (SAC)" },
];

export const DOCUMENT_STATUS_OPTIONS: Option[] = [
  { value: "DRAFT", label: "Draft" },
  { value: "POSTED", label: "Posted" },
  { value: "PARTIALLY_PAID", label: "Partly paid" },
  { value: "PAID", label: "Paid" },
  { value: "VOID", label: "Void" },
];

export const ROLE_OPTIONS: Option[] = ROLES.map((role) => ({ value: role, label: ROLE_LABELS[role] }));

/* --- Human labels for enum values ---------------------------------------- */

export const ACCOUNT_TYPE_LABELS: Record<AccountType, string> = {
  ASSET: "Asset",
  LIABILITY: "Liability",
  EQUITY: "Equity",
  INCOME: "Income",
  EXPENSE: "Expense",
};

export const NORMAL_BALANCE_LABELS: Record<NormalBalance, string> = {
  DEBIT: "Debit",
  CREDIT: "Credit",
};

export const VOUCHER_TYPE_LABELS: Record<VoucherType, string> = {
  JOURNAL: "Journal",
  PAYMENT: "Payment",
  RECEIPT: "Receipt",
  SALES: "Sales",
  PURCHASE: "Purchase",
  CONTRA: "Contra",
  OPENING: "Opening",
};

export const PERIOD_STATUS_LABELS: Record<PeriodStatus, string> = {
  OPEN: "Open",
  SOFT_LOCKED: "Soft locked",
  LOCKED: "Locked",
  CLOSED: "Closed",
};

export const ORGANIZATION_TYPE_LABELS: Record<OrganizationType, string> = {
  STANDALONE: "Standalone",
  CA_FIRM: "CA firm",
  CLIENT: "Client",
};

export const PAYMENT_TYPE_LABELS: Record<PaymentType, string> = {
  RECEIPT: "Receipt",
  PAYMENT: "Payment",
};

export const PAYMENT_MODE_LABELS: Record<PaymentMode, string> = {
  CASH: "Cash",
  BANK: "Bank",
  UPI: "UPI",
  CHEQUE: "Cheque",
  CARD: "Card",
  OTHER: "Other",
};

export const HSN_CODE_TYPE_LABELS: Record<HsnCodeType, string> = {
  GOODS: "Goods",
  SERVICE: "Service",
};

export const SUPPLY_TYPE_LABELS: Record<SupplyType, string> = {
  INTRA_STATE: "Intra-state",
  INTER_STATE: "Inter-state",
};

/* --- GST state codes (the `place_of_supply` vocabulary) ------------------- */

export const INDIAN_STATES: Option[] = [
  { value: "01", label: "01 — Jammu & Kashmir" },
  { value: "02", label: "02 — Himachal Pradesh" },
  { value: "03", label: "03 — Punjab" },
  { value: "04", label: "04 — Chandigarh" },
  { value: "05", label: "05 — Uttarakhand" },
  { value: "06", label: "06 — Haryana" },
  { value: "07", label: "07 — Delhi" },
  { value: "08", label: "08 — Rajasthan" },
  { value: "09", label: "09 — Uttar Pradesh" },
  { value: "10", label: "10 — Bihar" },
  { value: "11", label: "11 — Sikkim" },
  { value: "12", label: "12 — Arunachal Pradesh" },
  { value: "13", label: "13 — Nagaland" },
  { value: "14", label: "14 — Manipur" },
  { value: "15", label: "15 — Mizoram" },
  { value: "16", label: "16 — Tripura" },
  { value: "17", label: "17 — Meghalaya" },
  { value: "18", label: "18 — Assam" },
  { value: "19", label: "19 — West Bengal" },
  { value: "20", label: "20 — Jharkhand" },
  { value: "21", label: "21 — Odisha" },
  { value: "22", label: "22 — Chhattisgarh" },
  { value: "23", label: "23 — Madhya Pradesh" },
  { value: "24", label: "24 — Gujarat" },
  { value: "26", label: "26 — Dadra & Nagar Haveli" },
  { value: "27", label: "27 — Maharashtra" },
  { value: "29", label: "29 — Karnataka" },
  { value: "30", label: "30 — Goa" },
  { value: "31", label: "31 — Lakshadweep" },
  { value: "32", label: "32 — Kerala" },
  { value: "33", label: "33 — Tamil Nadu" },
  { value: "34", label: "34 — Puducherry" },
  { value: "35", label: "35 — Andaman & Nicobar" },
  { value: "36", label: "36 — Telangana" },
  { value: "37", label: "37 — Andhra Pradesh" },
  { value: "38", label: "38 — Ladakh" },
];

export function stateLabel(code: string | null | undefined): string {
  if (!code) return "\u2014";
  return INDIAN_STATES.find((state) => state.value === code)?.label ?? code;
}

/** Look up a label in any option list, falling back to the raw value. */
export function labelFor(options: Option[], value: string | null | undefined, fallback = "\u2014"): string {
  if (!value) return fallback;
  return options.find((option) => option.value === value)?.label ?? value;
}

export function labelsFor(options: Option[], values: string[]): string {
  return values.map((value) => labelFor(options, value)).join(", ");
}

/** Turn a `Record<string, string>` of labels into a sorted option list. */
export function toOptions(labels: Record<string, string>): Option[] {
  return Object.entries(labels).map(([value, label]) => ({ value, label }));
}
