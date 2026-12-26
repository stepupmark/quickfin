import { get, listAll, post } from "@/lib/api/client";
import type { Organization } from "@/lib/api/models";

export interface CreateOrganizationPayload {
  name: string;
  legal_name?: string;
  organization_type?: Organization["organization_type"];
  parent?: string | null;
  base_currency?: string;
  country_code?: string;
  state_code?: string;
  gstin?: string;
  pan?: string;
  timezone?: string;
}

export const organizationsApi = {
  /** Every organisation the caller can access (a bare array, not paginated). */
  list: () => listAll<Organization>("/organizations/"),

  retrieve: (id: string) => get<Organization>(`/organizations/${id}/`),

  create: (payload: CreateOrganizationPayload) => post<Organization>("/organizations/", payload),
};
