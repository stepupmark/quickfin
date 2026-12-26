import { del, get, getPaginated, patch, post } from "@/lib/api/client";
import type { Allocation, Payment, PaymentMode, PaymentType } from "@/lib/api/models";
import type { ListParams } from "@/lib/api/types";

export interface PaymentPayload {
  payment_type: PaymentType;
  payment_date: string;
  amount: string;
  customer?: string;
  supplier?: string;
  mode?: PaymentMode;
  bank_account?: string | null;
  instrument_no?: string;
  reference?: string;
  narration?: string;
}

export interface AllocationPayload {
  amount: string;
  invoice?: string;
  bill?: string;
}

export const paymentsApi = {
  list: (params?: ListParams) => getPaginated<Payment>("/payments/", params),
  retrieve: (id: string) => get<Payment>(`/payments/${id}/`),
  create: (payload: PaymentPayload) => post<Payment>("/payments/", payload),
  /** Only a DRAFT may be edited. */
  update: (id: string, payload: Partial<PaymentPayload>) =>
    patch<Payment>(`/payments/${id}/`, payload),
  remove: (id: string) => del<void>(`/payments/${id}/`),
  post: (id: string, body: { posting_date?: string } = {}) => post<Payment>(`/payments/${id}/post/`, body),
  void: (id: string, body: { reversal_date?: string } = {}) => post<Payment>(`/payments/${id}/void/`, body),
  pdfPath: (id: string) => `/payments/${id}/pdf/`,

  allocations: {
    list: (paymentId: string) => get<Allocation[]>(`/payments/${paymentId}/allocations/`),
    create: (paymentId: string, payload: AllocationPayload) =>
      post<Allocation>(`/payments/${paymentId}/allocations/`, payload),
    remove: (paymentId: string, allocationId: string) =>
      del<void>(`/payments/${paymentId}/allocations/${allocationId}/`),
  },
};
