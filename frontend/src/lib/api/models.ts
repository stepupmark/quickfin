/**
 * Domain models as the API returns them.
 *
 * Rule of thumb: every monetary or quantity field is a fixed-scale decimal
 * **string** (e.g. "1180.0000"). Never widen these to `number`.
 */

/* --- Enumerations --------------------------------------------------------- */

export type AccountType = "ASSET" | "LIABILITY" | "EQUITY" | "INCOME" | "EXPENSE";
export type NormalBalance = "DEBIT" | "CREDIT";
export type VoucherType =
  | "JOURNAL"
  | "PAYMENT"
  | "RECEIPT"
  | "SALES"
  | "PURCHASE"
  | "CONTRA"
  | "OPENING";
export type EntryStatus = "DRAFT" | "POSTED";

export type PeriodStatus = "OPEN" | "SOFT_LOCKED" | "LOCKED" | "CLOSED";
export type OrganizationType = "STANDALONE" | "CA_FIRM" | "CLIENT";

export type DocumentStatus = "DRAFT" | "POSTED" | "PARTIALLY_PAID" | "PAID" | "VOID";
export type SupplyType = "INTRA_STATE" | "INTER_STATE";

export type PaymentType = "RECEIPT" | "PAYMENT";
export type PaymentMode = "CASH" | "BANK" | "UPI" | "CHEQUE" | "CARD" | "OTHER";

export type HsnCodeType = "GOODS" | "SERVICE";
export type StatementPartyType = "CUSTOMER" | "SUPPLIER";

/* --- Organisation & setup ------------------------------------------------- */

export interface Organization {
  id: string;
  name: string;
  legal_name: string;
  slug: string;
  organization_type: OrganizationType;
  parent: string | null;
  base_currency: string;
  country_code: string;
  state_code: string;
  gstin: string;
  pan: string;
  timezone: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface FinancialYear {
  id: string;
  name: string;
  start_date: string;
  end_date: string;
  is_closed: boolean;
  closed_at: string | null;
  created_at: string;
}

export interface AccountingPeriod {
  id: string;
  financial_year: string;
  financial_year_name: string;
  name: string;
  period_start: string;
  period_end: string;
  status: PeriodStatus;
  is_open_for_posting: boolean;
  locked_at: string | null;
  locked_by: string | null;
}

/* --- Chart of accounts ---------------------------------------------------- */

export interface Account {
  id: string;
  code: string;
  name: string;
  account_type: AccountType;
  parent: string | null;
  parent_code: string | null;
  is_group: boolean;
  is_active: boolean;
  system_key: string;
  description: string;
  currency: string;
  normal_balance: NormalBalance;
  created_at: string;
  updated_at: string;
}

/* --- Journal -------------------------------------------------------------- */

export interface JournalLine {
  line_no: number;
  account: string;
  account_code: string;
  account_name: string;
  debit: string;
  credit: string;
  description: string;
}

export interface JournalEntry {
  id: string;
  entry_number: string;
  entry_date: string;
  posting_date: string;
  voucher_type: VoucherType;
  status: EntryStatus;
  narration: string;
  reference: string;
  currency: string;
  total_debit: string;
  total_credit: string;
  posted_at: string | null;
  posted_by: string | null;
  created_by: string | null;
  reversal_of: string | null;
  reversal_of_number: string | null;
  is_reversed: boolean;
  lines: JournalLine[];
  created_at: string;
  updated_at: string;
}

/* --- Parties -------------------------------------------------------------- */

export interface Customer {
  id: string;
  name: string;
  legal_name: string;
  gstin: string;
  pan: string;
  state_code: string;
  display_state_code: string;
  is_gst_registered: boolean;
  billing_address: string;
  shipping_address: string;
  email: string;
  phone: string;
  credit_days: number;
  opening_balance: string;
  notes: string;
  is_active: boolean;
  receivable_account: string | null;
  created_at: string;
  updated_at: string;
}

export interface Supplier {
  id: string;
  name: string;
  legal_name: string;
  gstin: string;
  pan: string;
  state_code: string;
  display_state_code: string;
  is_gst_registered: boolean;
  billing_address: string;
  shipping_address: string;
  email: string;
  phone: string;
  credit_days: number;
  opening_balance: string;
  notes: string;
  is_active: boolean;
  payable_account: string | null;
  created_at: string;
  updated_at: string;
}

/* --- GST masters ---------------------------------------------------------- */

export interface TaxRate {
  id: string;
  name: string;
  total_rate: string;
  cgst_rate: string;
  sgst_rate: string;
  igst_rate: string;
  cess_rate: string;
  effective_from: string | null;
  effective_to: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface HsnCode {
  id: string;
  code: string;
  code_type: HsnCodeType;
  description: string;
  default_tax_rate: string | null;
  default_tax_rate_name: string | null;
  is_active: boolean;
  created_at?: string;
  updated_at?: string;
}

/* --- Documents (sales & purchases) ---------------------------------------- */

export interface DocumentLine {
  id: string;
  line_no: number;
  item_name: string;
  description: string;
  hsn_code: string;
  quantity: string;
  uom: string;
  unit_price: string;
  discount: string;
  taxable_value: string;
  tax_rate: string | null;
  tax_rate_name: string | null;
  cgst: string;
  sgst: string;
  igst: string;
  cess: string;
  line_total: string;
  /** Sales-side override. */
  revenue_account: string | null;
  revenue_account_code: string | null;
  /** Purchase-side override. */
  expense_account: string | null;
  expense_account_code: string | null;
}

/** The shared read shape of every sales / purchase document. */
export interface DocumentBase {
  id: string;
  number: string;
  document_date: string;
  due_date: string | null;
  place_of_supply: string;
  supply_type: SupplyType;
  reference: string;
  narration: string;
  terms: string;
  discount_total: string;
  taxable_value: string;
  cgst_total: string;
  sgst_total: string;
  igst_total: string;
  cess_total: string;
  tax_total: string;
  round_off: string;
  grand_total: string;
  amount_in_words: string;
  status: DocumentStatus;
  journal_entry: string | null;
  journal_entry_number: string | null;
  posted_at: string | null;
  posted_by: string | null;
  is_reversed: boolean;
  allocated_amount: string;
  outstanding_amount: string;
  lines: DocumentLine[];
  created_at: string;
  updated_at: string;
}

export interface SalesInvoice extends DocumentBase {
  customer: string;
  customer_name: string;
}

export interface CreditNote extends DocumentBase {
  customer: string;
  customer_name: string;
  against_invoice: string | null;
  against_invoice_number: string | null;
}

export interface PurchaseBill extends DocumentBase {
  supplier: string;
  supplier_name: string;
  supplier_bill_no: string;
  supplier_bill_date: string | null;
  itc_eligible: boolean;
  reverse_charge: boolean;
}

export interface DebitNote extends PurchaseBill {
  against_bill: string | null;
  against_bill_number: string | null;
}

/* --- Payments ------------------------------------------------------------- */

export interface Allocation {
  id: string;
  payment: string;
  invoice: string | null;
  bill: string | null;
  document_kind: "SALES_INVOICE" | "PURCHASE_BILL";
  document_id: string;
  document_number: string;
  document_date: string;
  amount: string;
  created_at: string;
}

export interface Payment {
  id: string;
  number: string;
  payment_type: PaymentType;
  customer: string | null;
  supplier: string | null;
  party_name: string;
  payment_date: string;
  mode: PaymentMode;
  bank_account: string | null;
  bank_account_code: string | null;
  instrument_no: string;
  reference: string;
  amount: string;
  unallocated_amount: string;
  narration: string;
  status: DocumentStatus;
  journal_entry: string | null;
  journal_entry_number: string | null;
  posted_at: string | null;
  posted_by: string | null;
  is_reversed: boolean;
  allocations: Allocation[];
  created_at: string;
  updated_at: string;
}

/* --- Reports -------------------------------------------------------------- */

export interface TrialBalanceLine {
  account_id: string;
  code: string;
  name: string;
  account_type: AccountType;
  debit_total: string;
  credit_total: string;
  net_debit: string;
  net_credit: string;
  balance: string;
}

export interface TrialBalance {
  start: string | null;
  as_of: string | null;
  lines: TrialBalanceLine[];
  total_debit: string;
  total_credit: string;
  is_balanced: boolean;
}

export interface GeneralLedgerRow {
  entry_id: string;
  entry_number: string;
  entry_date: string;
  narration: string;
  description: string;
  debit: string;
  credit: string;
  balance: string;
}

export interface GeneralLedger {
  account: { account_id: string; code: string; name: string };
  date_from: string | null;
  date_to: string | null;
  opening_balance: string;
  rows: GeneralLedgerRow[];
  total_debit: string;
  total_credit: string;
  closing_balance: string;
}

export interface ProfitLossLine {
  account_id: string;
  code: string;
  name: string;
  amount: string;
}

export interface ProfitAndLoss {
  start: string | null;
  end: string | null;
  income_lines: ProfitLossLine[];
  expense_lines: ProfitLossLine[];
  total_income: string;
  total_expense: string;
  net_profit: string;
}

export interface BalanceSheetLine {
  code: string;
  name: string;
  amount: string;
}

export interface BalanceSheet {
  as_of: string | null;
  assets: BalanceSheetLine[];
  liabilities: BalanceSheetLine[];
  equity: BalanceSheetLine[];
  total_assets: string;
  total_liabilities: string;
  total_equity: string;
  current_earnings: string;
  total_liabilities_and_equity: string;
  difference: string;
  is_balanced: boolean;
}

export interface DayBookLine {
  account_code: string;
  account_name: string;
  description: string;
  debit: string;
  credit: string;
}

export interface DayBookRow {
  entry_id: string;
  entry_number: string;
  entry_date: string;
  voucher_type: VoucherType;
  narration: string;
  reference: string;
  total_debit: string;
  total_credit: string;
  lines: DayBookLine[];
}

export interface DayBook {
  start: string | null;
  end: string | null;
  rows: DayBookRow[];
  total_debit: string;
  total_credit: string;
}

export interface RegisterTotals {
  taxable_value: string;
  cgst: string;
  sgst: string;
  igst: string;
  cess: string;
  grand_total: string;
}

export interface RegisterRow {
  kind: "INVOICE" | "CREDIT_NOTE" | "BILL" | "DEBIT_NOTE";
  document_id: string;
  number: string;
  document_date: string;
  due_date: string | null;
  party_id: string;
  party_name: string;
  party_gstin: string;
  place_of_supply: string;
  supply_type: SupplyType;
  taxable_value: string;
  cgst: string;
  sgst: string;
  igst: string;
  cess: string;
  grand_total: string;
  status: DocumentStatus;
}

export interface RegisterReport {
  start: string | null;
  end: string | null;
  count: number;
  totals: RegisterTotals;
  rows: RegisterRow[];
}

export interface AgingBuckets {
  days_0_30: string;
  days_31_60: string;
  days_61_90: string;
  days_over_90: string;
}

export interface AgingParty extends AgingBuckets {
  party_id: string;
  party_name: string;
  total: string;
}

export interface AgingReport {
  as_of: string | null;
  parties: AgingParty[];
  bucket_totals: AgingBuckets;
  total: string;
}

export interface StatementRow {
  date: string;
  kind: "INVOICE" | "CREDIT_NOTE" | "BILL" | "DEBIT_NOTE" | "RECEIPT" | "PAYMENT";
  document_id: string;
  number: string;
  due_date: string | null;
  debit: string;
  credit: string;
  balance: string;
}

export interface PartyStatement {
  party_type: StatementPartyType;
  party_id: string;
  party_name: string;
  date_from: string | null;
  date_to: string | null;
  opening_balance: string;
  rows: StatementRow[];
  total_debit: string;
  total_credit: string;
  closing_balance: string;
}

export interface GstSideTotals {
  taxable_value: string;
  cgst: string;
  sgst: string;
  igst: string;
  cess: string;
  tax_total: string;
}

export interface GstSummary {
  start: string | null;
  end: string | null;
  outward: GstSideTotals;
  inward_itc: GstSideTotals;
  net_tax_payable: string;
}

export interface Gstr1B2BRow {
  invoice_number: string;
  invoice_date: string;
  party_gstin: string;
  party_name: string;
  place_of_supply: string;
  supply_type: SupplyType;
  invoice_value: string;
  taxable_value: string;
  cgst: string;
  sgst: string;
  igst: string;
  cess: string;
}

export interface Gstr1Totals {
  invoice_value: string;
  taxable_value: string;
  cgst: string;
  sgst: string;
  igst: string;
  cess: string;
}

export interface Gstr1RateWise {
  key: string;
  taxable_value: string;
  cgst: string;
  sgst: string;
  igst: string;
  cess: string;
}

export interface Gstr1Hsn {
  key: string;
  taxable_value: string;
  cgst: string;
  sgst: string;
  igst: string;
  cess: string;
  quantity: string;
}

export interface Gstr1 {
  start: string | null;
  end: string | null;
  b2b: Gstr1B2BRow[];
  b2b_totals: Gstr1Totals;
  b2b_credit_notes: Gstr1B2BRow[];
  b2b_credit_note_totals: Gstr1Totals;
  rate_wise: Gstr1RateWise[];
  hsn_summary: Gstr1Hsn[];
}

export interface Gstr3bHead {
  igst: string;
  cgst: string;
  sgst: string;
  cess: string;
}

export interface Gstr3b {
  start: string | null;
  end: string | null;
  outward_taxable_supplies: { taxable_value: string } & Gstr3bHead;
  itc_available: Gstr3bHead;
  tax_payable: Gstr3bHead & { total: string };
}

/* --- Seed helper responses ------------------------------------------------ */

export interface SeedAccountsResponse {
  created: number;
  accounts: Account[];
}

export interface SeedTaxRatesResponse {
  created: number;
  tax_rates: TaxRate[];
}
