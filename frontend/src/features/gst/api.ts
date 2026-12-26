import { del, get, getPaginated, listAll, patch, post } from "@/lib/api/client";
import type { HsnCode, HsnCodeType, SeedTaxRatesResponse, TaxRate } from "@/lib/api/models";
import type { ListParams } from "@/lib/api/types";

export interface TaxRatePayload {
  name?: string;
  total_rate?: string;
  cgst_rate?: string;
  sgst_rate?: string;
  igst_rate?: string;
  cess_rate?: string;
  effective_from?: string | null;
  effective_to?: string | null;
  is_active?: boolean;
}

export interface HsnCodePayload {
  code?: string;
  code_type?: HsnCodeType;
  description?: string;
  default_tax_rate?: string | null;
  is_active?: boolean;
}

export const taxRatesApi = {
  list: (params?: ListParams) => getPaginated<TaxRate>("/gst/tax-rates/", params),
  all: () => listAll<TaxRate>("/gst/tax-rates/", { is_active: true }),
  retrieve: (id: string) => get<TaxRate>(`/gst/tax-rates/${id}/`),
  create: (payload: TaxRatePayload) => post<TaxRate>("/gst/tax-rates/", payload),
  update: (id: string, payload: TaxRatePayload) => patch<TaxRate>(`/gst/tax-rates/${id}/`, payload),
  deactivate: (id: string) => del<void>(`/gst/tax-rates/${id}/`),
  seedDefaults: () => post<SeedTaxRatesResponse>("/gst/tax-rates/seed-defaults/", {}),
};

export const hsnCodesApi = {
  list: (params?: ListParams) => getPaginated<HsnCode>("/gst/hsn-codes/", params),
  all: () => listAll<HsnCode>("/gst/hsn-codes/", { is_active: true }),
  retrieve: (id: string) => get<HsnCode>(`/gst/hsn-codes/${id}/`),
  create: (payload: HsnCodePayload) => post<HsnCode>("/gst/hsn-codes/", payload),
  update: (id: string, payload: HsnCodePayload) => patch<HsnCode>(`/gst/hsn-codes/${id}/`, payload),
  deactivate: (id: string) => del<void>(`/gst/hsn-codes/${id}/`),
};
