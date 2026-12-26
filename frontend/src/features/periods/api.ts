import { get, getPaginated, listAll, post } from "@/lib/api/client";
import type { AccountingPeriod, FinancialYear, PeriodStatus } from "@/lib/api/models";
import type { ListParams } from "@/lib/api/types";

export interface CreateFinancialYearPayload {
  name: string;
  start_date: string;
  end_date: string;
  generate_periods?: boolean;
}

export const financialYearsApi = {
  list: (params?: ListParams) => getPaginated<FinancialYear>("/financial-years/", params),

  all: () => listAll<FinancialYear>("/financial-years/"),

  retrieve: (id: string) => get<FinancialYear>(`/financial-years/${id}/`),

  create: (payload: CreateFinancialYearPayload) => post<FinancialYear>("/financial-years/", payload),
};

export const accountingPeriodsApi = {
  list: (params?: ListParams) => getPaginated<AccountingPeriod>("/accounting-periods/", params),

  all: (params?: ListParams) => listAll<AccountingPeriod>("/accounting-periods/", params),

  retrieve: (id: string) => get<AccountingPeriod>(`/accounting-periods/${id}/`),

  setStatus: (id: string, status: PeriodStatus) =>
    post<AccountingPeriod>(`/accounting-periods/${id}/status/`, { status }),
};
