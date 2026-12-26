import { get } from "@/lib/api/client";
import type {
  AgingReport,
  BalanceSheet,
  DayBook,
  GeneralLedger,
  GstSummary,
  Gstr1,
  Gstr3b,
  PartyStatement,
  ProfitAndLoss,
  RegisterReport,
  StatementPartyType,
  TrialBalance,
} from "@/lib/api/models";

export interface DateRangeParams {
  start?: string;
  end?: string;
  [key: string]: string | number | boolean | undefined;
}

export interface AsOfParams {
  as_of?: string;
  [key: string]: string | number | boolean | undefined;
}

export interface GeneralLedgerParams {
  account_id: string;
  date_from?: string;
  date_to?: string;
}

export interface PartyStatementParams {
  party_type: StatementPartyType;
  party_id: string;
  date_from?: string;
  date_to?: string;
}

export const reportsApi = {
  trialBalance: (params: DateRangeParams & { as_of?: string }) =>
    get<TrialBalance>("/reports/trial-balance/", { params }),

  generalLedger: (params: GeneralLedgerParams) =>
    get<GeneralLedger>("/reports/general-ledger/", { params }),

  profitAndLoss: (params: DateRangeParams & { as_of?: string }) =>
    get<ProfitAndLoss>("/reports/profit-and-loss/", { params }),

  balanceSheet: (params: AsOfParams) => get<BalanceSheet>("/reports/balance-sheet/", { params }),

  dayBook: (params: DateRangeParams) => get<DayBook>("/reports/day-book/", { params }),

  salesRegister: (params: DateRangeParams) =>
    get<RegisterReport>("/reports/sales-register/", { params }),

  purchaseRegister: (params: DateRangeParams) =>
    get<RegisterReport>("/reports/purchase-register/", { params }),

  receivablesAging: (params: AsOfParams) =>
    get<AgingReport>("/reports/receivables-aging/", { params }),

  payablesAging: (params: AsOfParams) => get<AgingReport>("/reports/payables-aging/", { params }),

  partyStatement: (params: PartyStatementParams) =>
    get<PartyStatement>("/reports/party-statement/", { params }),

  gstSummary: (params: DateRangeParams) => get<GstSummary>("/gst/summary/", { params }),

  gstr1: (params: DateRangeParams) => get<Gstr1>("/gst/gstr-1/", { params }),

  gstr3b: (params: DateRangeParams) => get<Gstr3b>("/gst/gstr-3b/", { params }),
};
