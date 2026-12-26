import { useQuery } from "@tanstack/react-query";

import { Select, type SelectOption } from "@/components/ui/Select";
import { accountsApi } from "@/features/accounts/api";
import { customersApi, suppliersApi } from "@/features/parties/api";
import { hsnCodesApi, taxRatesApi } from "@/features/gst/api";
import type { Account, AccountType } from "@/lib/api/models";
import { qk } from "@/lib/api/queryKeys";
import { formatRate } from "@/lib/money";

/** Load the postable chart of accounts once and share it across pickers. */
export function usePostableAccounts(enabled = true) {
  return useQuery({
    queryKey: qk.accounts.all(),
    queryFn: () => accountsApi.postable(),
    staleTime: 5 * 60_000,
    enabled,
  });
}

export function accountOption(account: Account): SelectOption {
  return { value: account.id, label: `${account.code} — ${account.name}` };
}

export interface AccountSelectProps {
  value?: string | null;
  onChange: (value: string) => void;
  id?: string;
  placeholder?: string;
  disabled?: boolean;
  className?: string;
  /** Restrict to one of the five account types. */
  accountType?: AccountType;
  "aria-invalid"?: boolean;
}

/** A picker over the postable (leaf, active) chart of accounts. */
export function AccountSelect({
  value,
  onChange,
  id,
  placeholder = "Select account",
  disabled,
  className,
  accountType,
  ...aria
}: AccountSelectProps) {
  const { data, isLoading } = usePostableAccounts();
  const options = (data ?? [])
    .filter((account) => !accountType || account.account_type === accountType)
    .map(accountOption);

  return (
    <Select
      id={id}
      value={value ?? null}
      onValueChange={onChange}
      options={options}
      placeholder={isLoading ? "Loading accounts…" : placeholder}
      emptyLabel={placeholder}
      disabled={disabled || isLoading}
      className={className}
      aria-invalid={aria["aria-invalid"]}
    />
  );
}

export interface PartySelectProps {
  value?: string | null;
  onChange: (value: string) => void;
  id?: string;
  placeholder?: string;
  disabled?: boolean;
  className?: string;
  "aria-invalid"?: boolean;
}

export function CustomerSelect({ value, onChange, id, placeholder = "Select customer", disabled, className, ...aria }: PartySelectProps) {
  const { data, isLoading } = useQuery({
    queryKey: qk.customers.all(),
    queryFn: () => customersApi.all(),
    staleTime: 60_000,
  });
  const options = (data ?? []).map((customer) => ({ value: customer.id, label: customer.name }));
  return (
    <Select
      id={id}
      value={value ?? null}
      onValueChange={onChange}
      options={options}
      placeholder={isLoading ? "Loading customers…" : placeholder}
      emptyLabel={placeholder}
      disabled={disabled || isLoading}
      className={className}
      aria-invalid={aria["aria-invalid"]}
    />
  );
}

export function SupplierSelect({ value, onChange, id, placeholder = "Select supplier", disabled, className, ...aria }: PartySelectProps) {
  const { data, isLoading } = useQuery({
    queryKey: qk.suppliers.all(),
    queryFn: () => suppliersApi.all(),
    staleTime: 60_000,
  });
  const options = (data ?? []).map((supplier) => ({ value: supplier.id, label: supplier.name }));
  return (
    <Select
      id={id}
      value={value ?? null}
      onValueChange={onChange}
      options={options}
      placeholder={isLoading ? "Loading suppliers…" : placeholder}
      emptyLabel={placeholder}
      disabled={disabled || isLoading}
      className={className}
      aria-invalid={aria["aria-invalid"]}
    />
  );
}

export function TaxRateSelect({ value, onChange, id, placeholder = "Select rate", disabled, className, ...aria }: PartySelectProps) {
  const { data, isLoading } = useQuery({
    queryKey: qk.taxRates.all(),
    queryFn: () => taxRatesApi.all(),
    staleTime: 5 * 60_000,
  });
  const options = (data ?? []).map((rate) => ({
    value: rate.id,
    label: `${rate.name} (${formatRate(rate.total_rate)})`,
  }));
  return (
    <Select
      id={id}
      value={value ?? null}
      onValueChange={onChange}
      options={options}
      placeholder={isLoading ? "Loading rates…" : placeholder}
      emptyLabel={placeholder}
      disabled={disabled || isLoading}
      className={className}
      aria-invalid={aria["aria-invalid"]}
    />
  );
}

export function HsnCodeSelect({ value, onChange, id, placeholder = "HSN/SAC", disabled, className, ...aria }: PartySelectProps) {
  const { data, isLoading } = useQuery({
    queryKey: qk.hsnCodes.all(),
    queryFn: () => hsnCodesApi.all(),
    staleTime: 5 * 60_000,
  });
  const options = (data ?? []).map((hsn) => ({
    value: hsn.code,
    label: hsn.description ? `${hsn.code} — ${hsn.description}` : hsn.code,
  }));
  return (
    <Select
      id={id}
      value={value ?? null}
      onValueChange={onChange}
      options={options}
      placeholder={isLoading ? "Loading codes…" : placeholder}
      emptyLabel={placeholder}
      disabled={disabled || isLoading}
      className={className}
      aria-invalid={aria["aria-invalid"]}
    />
  );
}
