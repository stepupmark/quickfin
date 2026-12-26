import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FolderTree, MoreHorizontal, Plus, Sprout } from "lucide-react";
import { useState } from "react";

import { Badge, StatusPill } from "@/components/ui/Badge";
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
import { accountsApi, type AccountPayload } from "@/features/accounts/api";
import type { Account, AccountType } from "@/lib/api/models";
import { qk } from "@/lib/api/queryKeys";
import { errorMessage, fieldErrors } from "@/lib/errors";
import { useListView } from "@/hooks/useListView";
import { ACCOUNT_TYPE_LABELS, ACCOUNT_TYPE_OPTIONS, NORMAL_BALANCE_LABELS } from "@/lib/options";

/** Groups only — used to pick a parent when creating an account. */
function useGroupAccounts() {
  return useQuery({
    queryKey: ["accounts", "groups"],
    queryFn: () => accountsApi.all({ is_group: true, is_active: true }),
    staleTime: 5 * 60_000,
  });
}

const TYPE_TONES: Record<AccountType, "info" | "warning" | "accent" | "success" | "danger"> = {
  ASSET: "info",
  LIABILITY: "warning",
  EQUITY: "accent",
  INCOME: "success",
  EXPENSE: "danger",
};

export default function ChartOfAccountsPage() {
  const { canWrite } = useAuth();
  const queryClient = useQueryClient();
  const list = useListView({ initialPageSize: 100 });
  const groups = useGroupAccounts();

  const [editing, setEditing] = useState<Account | null>(null);
  const [creating, setCreating] = useState(false);
  const [pendingDeactivate, setPendingDeactivate] = useState<Account | null>(null);
  const [confirmSeed, setConfirmSeed] = useState(false);

  const accounts = useQuery({
    queryKey: qk.accounts.list(list.params),
    queryFn: () => accountsApi.list(list.params),
  });

  function invalidate() {
    void queryClient.invalidateQueries({ queryKey: ["accounts"] });
  }

  const createAccount = useMutation({
    mutationFn: accountsApi.create,
    onSuccess: (created) => {
      invalidate();
      toast.success("Account created", `${created.code} — ${created.name}`);
      setCreating(false);
    },
    onError: (error) => toast.error("Could not create account", errorMessage(error)),
  });

  const updateAccount = useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: AccountPayload }) => accountsApi.update(id, payload),
    onSuccess: () => {
      invalidate();
      toast.success("Account updated");
      setEditing(null);
    },
    onError: (error) => toast.error("Could not update account", errorMessage(error)),
  });

  const deactivate = useMutation({
    mutationFn: (id: string) => accountsApi.deactivate(id),
    onSuccess: () => {
      invalidate();
      toast.success("Account deactivated", "It can no longer be posted to.");
      setPendingDeactivate(null);
    },
    onError: (error) => toast.error("Could not deactivate", errorMessage(error)),
  });

  const seedDefaults = useMutation({
    mutationFn: accountsApi.seedDefaults,
    onSuccess: (result) => {
      invalidate();
      toast.success(`${result.created} accounts seeded`, "The standard Indian chart of accounts is ready.");
    },
    onError: (error) => toast.error("Could not seed accounts", errorMessage(error)),
  });

  const columns: DataTableColumn<Account>[] = [
    {
      id: "code",
      header: "Code",
      width: "7rem",
      cell: (row) => <span className="figure text-[12.5px] text-ink-soft">{row.code}</span>,
    },
    {
      id: "name",
      header: "Account",
      cell: (row) => (
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span className={row.is_group ? "font-semibold text-ink" : "text-ink-soft"}>{row.name}</span>
            {row.is_group && <Badge tone="neutral">Group</Badge>}
          </div>
          {row.parent_code && <div className="text-[12px] text-faint">under {row.parent_code}</div>}
        </div>
      ),
    },
    {
      id: "type",
      header: "Type",
      width: "9rem",
      cell: (row) => <Badge tone={TYPE_TONES[row.account_type]}>{ACCOUNT_TYPE_LABELS[row.account_type]}</Badge>,
    },
    {
      id: "normal",
      header: "Normal",
      width: "8rem",
      hideBelow: "md",
      cell: (row) => <span className="text-muted">{NORMAL_BALANCE_LABELS[row.normal_balance]}</span>,
    },
    {
      id: "active",
      header: "Status",
      width: "8rem",
      hideBelow: "lg",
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
              <IconButton label="Account actions" size="sm" variant="ghost">
                <MoreHorizontal />
              </IconButton>
            </DropdownMenuTrigger>
            <DropdownMenuContent>
              <DropdownMenuItem onSelect={() => setEditing(row)}>Edit account</DropdownMenuItem>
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

  return (
    <div className="flex flex-col gap-6 animate-fade-up">
      <PageHeader
        eyebrow="Masters"
        title="Chart of accounts"
        description="The complete list of ledgers. Groups hold no entries themselves; only leaf accounts can be posted to."
        actions={
          canWrite && (
            <>
              <Button variant="outline" leftIcon={<Sprout />} onClick={() => setConfirmSeed(true)}>
                Seed defaults
              </Button>
              <Button variant="primary" leftIcon={<Plus />} onClick={() => setCreating(true)}>
                New account
              </Button>
            </>
          )
        }
        toolbar={
          <>
            <Input
              className="w-64"
              placeholder="Search by code or name…"
              value={list.search}
              onChange={(event) => list.setSearch(event.target.value)}
            />
            <Select
              className="w-40"
              value={list.filters.account_type ?? ""}
              onValueChange={(value) => list.setFilter("account_type", value)}
              options={[{ value: "", label: "All types" }, ...ACCOUNT_TYPE_OPTIONS]}
              emptyLabel="All types"
            />
          </>
        }
      />

      <Card className="overflow-hidden">
        <DataTable
          columns={columns}
          rows={accounts.data?.results ?? []}
          getRowId={(row) => row.id}
          loading={accounts.isLoading}
          empty={
            <EmptyState
              icon={<FolderTree />}
              title="No accounts yet"
              description="Seed the standard Indian chart of accounts, or add your own ledgers."
              action={
                canWrite && (
                  <Button variant="primary" leftIcon={<Sprout />} onClick={() => setConfirmSeed(true)}>
                    Seed default accounts
                  </Button>
                )
              }
            />
          }
        />
        {accounts.data && accounts.data.count > 0 && (
          <Pagination
            page={list.page}
            numPages={accounts.data.num_pages}
            count={accounts.data.count}
            pageSize={list.pageSize}
            onPageChange={list.setPage}
            onPageSizeChange={list.setPageSize}
          />
        )}
      </Card>

      <AccountDialog
        open={creating || !!editing}
        account={editing}
        groupOptions={(groups.data ?? []).map((group) => ({
          value: group.id,
          label: `${group.code} — ${group.name}`,
        }))}
        submitting={createAccount.isPending || updateAccount.isPending}
        serverErrors={fieldErrors(editing ? updateAccount.error : createAccount.error)}
        onOpenChange={(open) => {
          if (!open) {
            setCreating(false);
            setEditing(null);
          }
        }}
        onSubmit={(payload) => {
          if (editing) updateAccount.mutate({ id: editing.id, payload });
          else createAccount.mutate(payload);
        }}
      />

      <ConfirmDialog
        open={confirmSeed}
        onOpenChange={setConfirmSeed}
        title="Seed the default chart of accounts?"
        description="Adds the standard Indian chart of accounts (assets, liabilities, equity, income, expenses) to this company. Existing accounts are left untouched."
        confirmLabel="Seed accounts"
        loading={seedDefaults.isPending}
        onConfirm={() => seedDefaults.mutate()}
      />

      <ConfirmDialog
        open={!!pendingDeactivate}
        onOpenChange={(open) => !open && setPendingDeactivate(null)}
        title="Deactivate this account?"
        description="It stays in the chart and on old entries, but cannot be posted to again."
        confirmLabel="Deactivate"
        tone="danger"
        loading={deactivate.isPending}
        onConfirm={() => pendingDeactivate && deactivate.mutate(pendingDeactivate.id)}
      />
    </div>
  );
}

function AccountDialog({
  open,
  account,
  groupOptions,
  submitting,
  serverErrors,
  onOpenChange,
  onSubmit,
}: {
  open: boolean;
  account: Account | null;
  groupOptions: { value: string; label: string }[];
  submitting: boolean;
  serverErrors: Record<string, string>;
  onOpenChange: (open: boolean) => void;
  onSubmit: (payload: AccountPayload) => void;
}) {
  const [name, setName] = useState(account?.name ?? "");
  const [code, setCode] = useState(account?.code ?? "");
  const [accountType, setAccountType] = useState<AccountType>(account?.account_type ?? "ASSET");
  const [parent, setParent] = useState<string>(account?.parent ?? "");
  const [isGroup, setIsGroup] = useState(account?.is_group ?? false);
  const [isActive, setIsActive] = useState(account?.is_active ?? true);
  const [description, setDescription] = useState(account?.description ?? "");
  const [touched, setTouched] = useState(false);

  const nameError = touched && !name.trim() ? "Give the account a name." : serverErrors.name;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent size="md">
        <DialogHeader title={account ? "Edit account" : "New account"} description="Codes are auto-assigned when left blank." />
        <DialogBody className="flex flex-col gap-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-[1fr_8rem]">
            <Field label="Name" required error={nameError}>
              <Input autoFocus value={name} onChange={(event) => setName(event.target.value)} placeholder="Sales — Domestic" />
            </Field>
            <Field label="Code" hint="Optional" error={serverErrors.code}>
              <Input className="figure" value={code} onChange={(event) => setCode(event.target.value)} placeholder="4001" />
            </Field>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field label="Type" required error={serverErrors.account_type}>
              <Select
                value={accountType}
                onValueChange={(value) => setAccountType(value as AccountType)}
                options={ACCOUNT_TYPE_OPTIONS}
              />
            </Field>
            <Field label="Parent group" hint="Optional" error={serverErrors.parent}>
              <Select
                value={parent}
                onValueChange={setParent}
                options={groupOptions}
                placeholder="No parent"
                emptyLabel="No parent"
              />
            </Field>
          </div>

          <Field label="Description" hint="Optional">
            <Textarea rows={2} value={description} onChange={(event) => setDescription(event.target.value)} />
          </Field>

          <div className="flex flex-wrap gap-5">
            <label className="flex items-center gap-2 text-[13px] text-ink-soft">
              <Checkbox checked={isGroup} onCheckedChange={(checked) => setIsGroup(checked === true)} />
              This is a group (cannot be posted to)
            </label>
            {account && (
              <label className="flex items-center gap-2 text-[13px] text-ink-soft">
                <Checkbox checked={isActive} onCheckedChange={(checked) => setIsActive(checked === true)} />
                Active
              </label>
            )}
          </div>
        </DialogBody>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)} disabled={submitting}>
            Cancel
          </Button>
          <Button
            variant="primary"
            loading={submitting}
            onClick={() => {
              setTouched(true);
              if (!name.trim()) return;
              onSubmit({
                name: name.trim(),
                code: code.trim() || undefined,
                account_type: accountType,
                parent: parent || null,
                is_group: isGroup,
                description: description.trim() || undefined,
                ...(account ? { is_active: isActive } : {}),
              });
            }}
          >
            {account ? "Save changes" : "Create account"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
