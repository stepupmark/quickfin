import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { MoreHorizontal, Plus, Users } from "lucide-react";
import { useState } from "react";

import { AccountSelect } from "@/components/common/selects";
import { StatusPill } from "@/components/ui/Badge";
import { Button, IconButton } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Checkbox } from "@/components/ui/Checkbox";
import { DataTable, type DataTableColumn } from "@/components/ui/DataTable";
import { ConfirmDialog, Dialog, DialogBody, DialogContent, DialogFooter, DialogHeader } from "@/components/ui/Dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/DropdownMenu";
import { EmptyState } from "@/components/ui/Feedback";
import { Field } from "@/components/ui/Field";
import { Input, Textarea } from "@/components/ui/Input";
import { PageHeader } from "@/components/ui/PageHeader";
import { Pagination } from "@/components/ui/Pagination";
import { Select } from "@/components/ui/Select";
import { toast } from "@/components/ui/Toaster";
import { useAuth } from "@/features/auth/AuthProvider";
import { customersApi, suppliersApi, type PartyPayload } from "@/features/parties/api";
import type { Customer, Supplier } from "@/lib/api/models";
import type { ListParams, Paginated } from "@/lib/api/types";
import { qk } from "@/lib/api/queryKeys";
import { errorMessage, fieldErrors } from "@/lib/errors";
import { useListView } from "@/hooks/useListView";
import { INDIAN_STATES, stateLabel } from "@/lib/options";

type Party = Customer | Supplier;

/** The two party endpoints differ only by which control account they carry. */
interface PartyApi {
  list: (params?: ListParams) => Promise<Paginated<Party>>;
  create: (payload: PartyPayload) => Promise<Party>;
  update: (id: string, payload: PartyPayload) => Promise<Party>;
  deactivate: (id: string) => Promise<void>;
}

export function PartiesPage({ kind }: { kind: "customer" | "supplier" }) {
  const { canWrite } = useAuth();
  const queryClient = useQueryClient();
  const list = useListView({ initialPageSize: 50 });

  const isCustomer = kind === "customer";
  const api = (isCustomer ? customersApi : suppliersApi) as unknown as PartyApi;
  const noun = isCustomer ? "customer" : "supplier";

  const [editing, setEditing] = useState<Party | null>(null);
  const [creating, setCreating] = useState(false);
  const [pendingDeactivate, setPendingDeactivate] = useState<Party | null>(null);

  const parties = useQuery({
    queryKey: isCustomer ? qk.customers.list(list.params) : qk.suppliers.list(list.params),
    queryFn: () => api.list(list.params),
  });

  function invalidate() {
    void queryClient.invalidateQueries({ queryKey: [isCustomer ? "customers" : "suppliers"] });
  }

  const createParty = useMutation({
    mutationFn: (payload: PartyPayload) => api.create(payload),
    onSuccess: (created) => {
      invalidate();
      toast.success(`${isCustomer ? "Customer" : "Supplier"} created`, created.name);
      setCreating(false);
    },
    onError: (error) => toast.error(`Could not create ${noun}`, errorMessage(error)),
  });

  const updateParty = useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: PartyPayload }) => api.update(id, payload),
    onSuccess: () => {
      invalidate();
      toast.success(`${isCustomer ? "Customer" : "Supplier"} updated`);
      setEditing(null);
    },
    onError: (error) => toast.error(`Could not update ${noun}`, errorMessage(error)),
  });

  const deactivate = useMutation({
    mutationFn: (id: string) => api.deactivate(id),
    onSuccess: () => {
      invalidate();
      toast.success("Party deactivated", "They stay on old documents, but cannot be chosen on new ones.");
      setPendingDeactivate(null);
    },
    onError: (error) => toast.error("Could not deactivate", errorMessage(error)),
  });

  const columns: DataTableColumn<Party>[] = [
    {
      id: "name",
      header: "Name",
      cell: (row) => (
        <div className="min-w-0">
          <div className="font-medium text-ink">{row.name}</div>
          {row.legal_name && <div className="text-[12px] text-faint">{row.legal_name}</div>}
        </div>
      ),
    },
    {
      id: "gstin",
      header: "GSTIN",
      width: "12rem",
      cell: (row) =>
        row.is_gst_registered ? (
          <span className="figure text-[12.5px] text-ink-soft">{row.gstin || "—"}</span>
        ) : (
          <span className="text-faint">Unregistered</span>
        ),
    },
    {
      id: "state",
      header: "State",
      hideBelow: "md",
      cell: (row) => <span className="text-ink-soft">{stateLabel(row.state_code)}</span>,
    },
    {
      id: "contact",
      header: "Email / Phone",
      hideBelow: "lg",
      cell: (row) => (
        <div className="min-w-0 text-[12.5px]">
          {row.email ? <div className="truncate text-ink-soft">{row.email}</div> : null}
          {row.phone ? <div className="text-faint">{row.phone}</div> : null}
          {!row.email && !row.phone && <span className="text-faint">—</span>}
        </div>
      ),
    },
    {
      id: "credit_days",
      header: "Credit days",
      align: "right",
      width: "9rem",
      hideBelow: "md",
      cell: (row) => (
        <span className="text-ink-soft">
          <span className="figure">{row.credit_days}</span> <span className="text-faint">days</span>
        </span>
      ),
    },
    {
      id: "status",
      header: "Status",
      width: "8rem",
      hideBelow: "sm",
      cell: (row) => <StatusPill status={row.is_active ? "active" : "inactive"} />,
    },
    {
      id: "actions",
      header: "",
      align: "right",
      width: "3.5rem",
      cell: (row) =>
        canWrite ? (
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <IconButton label="Party actions" size="sm" variant="ghost">
                <MoreHorizontal />
              </IconButton>
            </DropdownMenuTrigger>
            <DropdownMenuContent>
              <DropdownMenuItem onSelect={() => setEditing(row)}>Edit</DropdownMenuItem>
              <DropdownMenuItem
                destructive
                disabled={!row.is_active}
                onSelect={() => setPendingDeactivate(row)}
              >
                Deactivate
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        ) : null,
    },
  ];

  const rows: Party[] = parties.data?.results ?? [];

  return (
    <div className="flex flex-col gap-6 animate-fade-up">
      <PageHeader
        eyebrow="Masters"
        title={isCustomer ? "Customers" : "Suppliers"}
        description={
          isCustomer
            ? "The people and businesses you invoice. A customer's state is the place of supply — it decides whether GST is charged as CGST/SGST or IGST."
            : "The vendors you buy from. A supplier's state is the place of supply, and their GSTIN decides the input tax credit you can claim."
        }
        actions={
          canWrite && (
            <Button variant="primary" leftIcon={<Plus />} onClick={() => setCreating(true)}>
              {isCustomer ? "New customer" : "New supplier"}
            </Button>
          )
        }
        toolbar={
          <>
            <Input
              className="w-64"
              placeholder="Search by name, GSTIN or phone…"
              value={list.search}
              onChange={(event) => list.setSearch(event.target.value)}
            />
            <Select
              className="w-56"
              value={list.filters.state_code ?? ""}
              onValueChange={(value) => list.setFilter("state_code", value)}
              options={[{ value: "", label: "All states" }, ...INDIAN_STATES]}
              emptyLabel="All states"
            />
          </>
        }
      />

      <Card className="overflow-hidden">
        <DataTable
          columns={columns}
          rows={rows}
          getRowId={(row) => row.id}
          loading={parties.isLoading}
          empty={
            <EmptyState
              icon={<Users />}
              title={isCustomer ? "No customers yet" : "No suppliers yet"}
              description={
                isCustomer
                  ? "Add the people and businesses you sell to — they'll show up when you raise an invoice."
                  : "Add the vendors you buy from — they'll show up when you record a bill."
              }
              action={
                canWrite && (
                  <Button variant="primary" leftIcon={<Plus />} onClick={() => setCreating(true)}>
                    {isCustomer ? "New customer" : "New supplier"}
                  </Button>
                )
              }
            />
          }
        />
        {parties.data && parties.data.count > 0 && (
          <Pagination
            page={list.page}
            numPages={parties.data.num_pages}
            count={parties.data.count}
            pageSize={list.pageSize}
            onPageChange={list.setPage}
            onPageSizeChange={list.setPageSize}
          />
        )}
      </Card>

      <PartyDialog
        key={editing ? editing.id : creating ? "new" : "closed"}
        open={creating || !!editing}
        kind={kind}
        party={editing}
        submitting={createParty.isPending || updateParty.isPending}
        serverErrors={fieldErrors(editing ? updateParty.error : createParty.error)}
        onOpenChange={(open) => {
          if (!open) {
            setCreating(false);
            setEditing(null);
          }
        }}
        onSubmit={(payload) => {
          if (editing) updateParty.mutate({ id: editing.id, payload });
          else createParty.mutate(payload);
        }}
      />

      <ConfirmDialog
        open={!!pendingDeactivate}
        onOpenChange={(open) => !open && setPendingDeactivate(null)}
        title={`Deactivate this ${noun}?`}
        description="They stay on old documents and in the ledger, but cannot be chosen on new ones."
        confirmLabel="Deactivate"
        tone="danger"
        loading={deactivate.isPending}
        onConfirm={() => pendingDeactivate && deactivate.mutate(pendingDeactivate.id)}
      />
    </div>
  );
}

function PartyDialog({
  open,
  kind,
  party,
  submitting,
  serverErrors,
  onOpenChange,
  onSubmit,
}: {
  open: boolean;
  kind: "customer" | "supplier";
  party: Party | null;
  submitting: boolean;
  serverErrors: Record<string, string>;
  onOpenChange: (open: boolean) => void;
  onSubmit: (payload: PartyPayload) => void;
}) {
  const isCustomer = kind === "customer";
  const noun = isCustomer ? "customer" : "supplier";

  const existingAccount = party
    ? "receivable_account" in party
      ? party.receivable_account
      : party.payable_account
    : null;

  const [name, setName] = useState(party?.name ?? "");
  const [legalName, setLegalName] = useState(party?.legal_name ?? "");
  const [gstin, setGstin] = useState(party?.gstin ?? "");
  const [pan, setPan] = useState(party?.pan ?? "");
  const [stateCode, setStateCode] = useState(party?.state_code ?? "");
  const [email, setEmail] = useState(party?.email ?? "");
  const [phone, setPhone] = useState(party?.phone ?? "");
  const [creditDays, setCreditDays] = useState(party ? String(party.credit_days) : "");
  const [openingBalance, setOpeningBalance] = useState(party?.opening_balance ?? "");
  const [billingAddress, setBillingAddress] = useState(party?.billing_address ?? "");
  const [shippingAddress, setShippingAddress] = useState(party?.shipping_address ?? "");
  const [notes, setNotes] = useState(party?.notes ?? "");
  const [account, setAccount] = useState<string>(existingAccount ?? "");
  const [isActive, setIsActive] = useState(party?.is_active ?? true);
  const [touched, setTouched] = useState(false);

  const nameError = touched && !name.trim() ? `Give the ${noun} a name.` : serverErrors.name;

  function submit() {
    setTouched(true);
    if (!name.trim()) return;
    onSubmit({
      name: name.trim(),
      legal_name: legalName.trim() || undefined,
      gstin: gstin.trim() || undefined,
      pan: pan.trim() || undefined,
      state_code: stateCode || undefined,
      email: email.trim() || undefined,
      phone: phone.trim() || undefined,
      credit_days: creditDays.trim() === "" ? undefined : Number(creditDays),
      opening_balance: openingBalance.trim() || undefined,
      billing_address: billingAddress.trim() || undefined,
      shipping_address: shippingAddress.trim() || undefined,
      notes: notes.trim() || undefined,
      ...(isCustomer
        ? { receivable_account: account || undefined }
        : { payable_account: account || undefined }),
      ...(party ? { is_active: isActive } : {}),
    });
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent size="lg">
        <DialogHeader
          title={party ? `Edit ${noun}` : `New ${noun}`}
          description="State is the place of supply; it decides how GST is split on documents."
        />
        <DialogBody className="flex flex-col gap-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field label="Name" required error={nameError}>
              <Input autoFocus value={name} onChange={(event) => setName(event.target.value)} placeholder="Ravi Kumar" />
            </Field>
            <Field label="Legal name" hint="Optional — used on tax invoices." error={serverErrors.legal_name}>
              <Input value={legalName} onChange={(event) => setLegalName(event.target.value)} />
            </Field>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field label="GSTIN" hint="Optional" error={serverErrors.gstin}>
              <Input className="figure" value={gstin} onChange={(event) => setGstin(event.target.value)} placeholder="27ABCDE1234F1Z5" />
            </Field>
            <Field label="PAN" hint="Optional" error={serverErrors.pan}>
              <Input className="figure" value={pan} onChange={(event) => setPan(event.target.value)} placeholder="ABCDE1234F" />
            </Field>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field
              label={isCustomer ? "Place of supply (state)" : "State"}
              error={serverErrors.state_code}
            >
              <Select
                value={stateCode}
                onValueChange={setStateCode}
                options={INDIAN_STATES}
                placeholder="Select state"
                emptyLabel="Select state"
              />
            </Field>
            <Field label="Credit days" hint="Optional" error={serverErrors.credit_days}>
              <Input
                type="number"
                min={0}
                value={creditDays}
                onChange={(event) => setCreditDays(event.target.value)}
                placeholder="30"
              />
            </Field>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field label="Email" hint="Optional" error={serverErrors.email}>
              <Input type="email" value={email} onChange={(event) => setEmail(event.target.value)} />
            </Field>
            <Field label="Phone" hint="Optional" error={serverErrors.phone}>
              <Input value={phone} onChange={(event) => setPhone(event.target.value)} />
            </Field>
          </div>

          <Field label="Opening balance" hint="Opening balance in rupees" error={serverErrors.opening_balance}>
            <Input
              className="figure"
              value={openingBalance}
              onChange={(event) => setOpeningBalance(event.target.value)}
              placeholder="0.00"
            />
          </Field>

          <Field label="Billing address" hint="Optional">
            <Textarea rows={2} value={billingAddress} onChange={(event) => setBillingAddress(event.target.value)} />
          </Field>

          <Field label="Shipping address" hint="Optional">
            <Textarea rows={2} value={shippingAddress} onChange={(event) => setShippingAddress(event.target.value)} />
          </Field>

          <Field label="Notes" hint="Optional">
            <Textarea rows={2} value={notes} onChange={(event) => setNotes(event.target.value)} />
          </Field>

          <Field
            label={isCustomer ? "Receivable account (optional override)" : "Payable account (optional override)"}
            hint="Leave blank to use the default control account."
            error={isCustomer ? serverErrors.receivable_account : serverErrors.payable_account}
          >
            {isCustomer ? (
              <AccountSelect value={account} onChange={setAccount} accountType="ASSET" placeholder="Use default receivable account" />
            ) : (
              <AccountSelect value={account} onChange={setAccount} accountType="LIABILITY" placeholder="Use default payable account" />
            )}
          </Field>

          {party && (
            <label className="flex items-center gap-2 text-[13px] text-ink-soft">
              <Checkbox checked={isActive} onCheckedChange={(checked) => setIsActive(checked === true)} />
              Active
            </label>
          )}
        </DialogBody>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)} disabled={submitting}>
            Cancel
          </Button>
          <Button variant="primary" loading={submitting} onClick={submit}>
            {party ? "Save changes" : `Create ${noun}`}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
