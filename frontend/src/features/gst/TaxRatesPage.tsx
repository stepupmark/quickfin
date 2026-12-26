import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { MoreHorizontal, Percent, Plus, Sprout } from "lucide-react";
import { useState } from "react";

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
import { Input } from "@/components/ui/Input";
import { PageHeader } from "@/components/ui/PageHeader";
import { Pagination } from "@/components/ui/Pagination";
import { toast } from "@/components/ui/Toaster";
import { useAuth } from "@/features/auth/AuthProvider";
import { taxRatesApi, type TaxRatePayload } from "@/features/gst/api";
import type { TaxRate } from "@/lib/api/models";
import { qk } from "@/lib/api/queryKeys";
import { formatDate } from "@/lib/dates";
import { errorMessage, fieldErrors } from "@/lib/errors";
import { formatRate, toDecimal } from "@/lib/money";
import { useListView } from "@/hooks/useListView";

export default function TaxRatesPage() {
  const { canWrite } = useAuth();
  const queryClient = useQueryClient();
  const list = useListView({ initialPageSize: 50 });

  const [editing, setEditing] = useState<TaxRate | null>(null);
  const [creating, setCreating] = useState(false);
  const [pendingDeactivate, setPendingDeactivate] = useState<TaxRate | null>(null);

  const rates = useQuery({
    queryKey: qk.taxRates.list(list.params),
    queryFn: () => taxRatesApi.list(list.params),
  });

  function invalidate() {
    void queryClient.invalidateQueries({ queryKey: ["tax-rates"] });
  }

  const createRate = useMutation({
    mutationFn: taxRatesApi.create,
    onSuccess: (created) => {
      invalidate();
      toast.success("Tax rate created", created.name);
      setCreating(false);
    },
    onError: (error) => toast.error("Could not create tax rate", errorMessage(error)),
  });

  const updateRate = useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: TaxRatePayload }) => taxRatesApi.update(id, payload),
    onSuccess: () => {
      invalidate();
      toast.success("Tax rate updated");
      setEditing(null);
    },
    onError: (error) => toast.error("Could not update tax rate", errorMessage(error)),
  });

  const deactivate = useMutation({
    mutationFn: (id: string) => taxRatesApi.deactivate(id),
    onSuccess: () => {
      invalidate();
      toast.success("Tax rate deactivated", "It can no longer be applied to new lines.");
      setPendingDeactivate(null);
    },
    onError: (error) => toast.error("Could not deactivate", errorMessage(error)),
  });

  const seedDefaults = useMutation({
    mutationFn: taxRatesApi.seedDefaults,
    onSuccess: (result) => {
      invalidate();
      toast.success(`${result.created} tax rates seeded`, "The standard GST slabs are ready to use.");
    },
    onError: (error) => toast.error("Could not seed tax rates", errorMessage(error)),
  });

  const columns: DataTableColumn<TaxRate>[] = [
    {
      id: "name",
      header: "Name",
      cell: (row) => <span className="font-medium text-ink">{row.name}</span>,
    },
    {
      id: "total_rate",
      header: "Total",
      align: "right",
      width: "7rem",
      cell: (row) => <span className="figure text-ink-soft">{formatRate(row.total_rate)}</span>,
    },
    {
      id: "cgst_rate",
      header: "CGST",
      align: "right",
      width: "6rem",
      hideBelow: "md",
      cell: (row) => <span className="figure text-ink-soft">{formatRate(row.cgst_rate)}</span>,
    },
    {
      id: "sgst_rate",
      header: "SGST",
      align: "right",
      width: "6rem",
      hideBelow: "md",
      cell: (row) => <span className="figure text-ink-soft">{formatRate(row.sgst_rate)}</span>,
    },
    {
      id: "igst_rate",
      header: "IGST",
      align: "right",
      width: "6rem",
      hideBelow: "lg",
      cell: (row) => <span className="figure text-ink-soft">{formatRate(row.igst_rate)}</span>,
    },
    {
      id: "cess_rate",
      header: "Cess",
      align: "right",
      width: "6rem",
      hideBelow: "lg",
      cell: (row) => <span className="figure text-ink-soft">{formatRate(row.cess_rate)}</span>,
    },
    {
      id: "effective_from",
      header: "Effective from",
      hideBelow: "lg",
      cell: (row) => <span className="text-muted">{formatDate(row.effective_from)}</span>,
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
              <IconButton label="Tax rate actions" size="sm" variant="ghost">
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

  const rows: TaxRate[] = rates.data?.results ?? [];

  return (
    <div className="flex flex-col gap-6 animate-fade-up">
      <PageHeader
        eyebrow="Masters"
        title="Tax rates"
        description="The GST slabs you can apply to lines. Intra-state supplies split the tax into CGST and SGST; inter-state supplies charge IGST."
        actions={
          canWrite && (
            <>
              <Button
                variant="outline"
                leftIcon={<Sprout />}
                loading={seedDefaults.isPending}
                onClick={() => seedDefaults.mutate()}
              >
                Seed defaults
              </Button>
              <Button variant="primary" leftIcon={<Plus />} onClick={() => setCreating(true)}>
                New tax rate
              </Button>
            </>
          )
        }
        toolbar={
          <Input
            className="w-64"
            placeholder="Search tax rates…"
            value={list.search}
            onChange={(event) => list.setSearch(event.target.value)}
          />
        }
      />

      <Card className="overflow-hidden">
        <DataTable
          columns={columns}
          rows={rows}
          getRowId={(row) => row.id}
          loading={rates.isLoading}
          empty={
            <EmptyState
              icon={<Percent />}
              title="No tax rates yet"
              description="Seed the standard GST slabs (0%, 5%, 12%, 18%, 28%), or add your own."
              action={
                canWrite && (
                  <Button
                    variant="primary"
                    leftIcon={<Sprout />}
                    loading={seedDefaults.isPending}
                    onClick={() => seedDefaults.mutate()}
                  >
                    Seed default tax rates
                  </Button>
                )
              }
            />
          }
        />
        {rates.data && rates.data.count > 0 && (
          <Pagination
            page={list.page}
            numPages={rates.data.num_pages}
            count={rates.data.count}
            pageSize={list.pageSize}
            onPageChange={list.setPage}
            onPageSizeChange={list.setPageSize}
          />
        )}
      </Card>

      <TaxRateDialog
        key={editing ? editing.id : creating ? "new" : "closed"}
        open={creating || !!editing}
        rate={editing}
        submitting={createRate.isPending || updateRate.isPending}
        serverErrors={fieldErrors(editing ? updateRate.error : createRate.error)}
        onOpenChange={(open) => {
          if (!open) {
            setCreating(false);
            setEditing(null);
          }
        }}
        onSubmit={(payload) => {
          if (editing) updateRate.mutate({ id: editing.id, payload });
          else createRate.mutate(payload);
        }}
      />

      <ConfirmDialog
        open={!!pendingDeactivate}
        onOpenChange={(open) => !open && setPendingDeactivate(null)}
        title="Deactivate this tax rate?"
        description="It stays on old documents, but cannot be applied to new lines."
        confirmLabel="Deactivate"
        tone="danger"
        loading={deactivate.isPending}
        onConfirm={() => pendingDeactivate && deactivate.mutate(pendingDeactivate.id)}
      />
    </div>
  );
}

function TaxRateDialog({
  open,
  rate,
  submitting,
  serverErrors,
  onOpenChange,
  onSubmit,
}: {
  open: boolean;
  rate: TaxRate | null;
  submitting: boolean;
  serverErrors: Record<string, string>;
  onOpenChange: (open: boolean) => void;
  onSubmit: (payload: TaxRatePayload) => void;
}) {
  const [name, setName] = useState(rate?.name ?? "");
  const [totalRate, setTotalRate] = useState(rate?.total_rate ?? "");
  const [cgstRate, setCgstRate] = useState(rate?.cgst_rate ?? "0.00");
  const [sgstRate, setSgstRate] = useState(rate?.sgst_rate ?? "0.00");
  const [igstRate, setIgstRate] = useState(rate?.igst_rate ?? "0.00");
  const [cessRate, setCessRate] = useState(rate?.cess_rate ?? "0.00");
  const [effectiveFrom, setEffectiveFrom] = useState(rate?.effective_from ?? "");
  const [effectiveTo, setEffectiveTo] = useState(rate?.effective_to ?? "");
  const [isActive, setIsActive] = useState(rate?.is_active ?? true);
  const [touched, setTouched] = useState(false);

  const nameError = touched && !name.trim() ? "Give the tax rate a name." : serverErrors.name;

  const splitHint =
    totalRate.trim() === ""
      ? "Intra-state supplies split the tax equally — CGST and SGST should each be half the total."
      : `Intra-state supplies split the tax equally — at ${formatRate(totalRate)} total, CGST and SGST should each be ${formatRate(
          toDecimal(totalRate).div(2),
        )}.`;

  function submit() {
    setTouched(true);
    if (!name.trim()) return;
    onSubmit({
      name: name.trim(),
      total_rate: totalRate.trim() || undefined,
      cgst_rate: cgstRate.trim() || undefined,
      sgst_rate: sgstRate.trim() || undefined,
      igst_rate: igstRate.trim() || undefined,
      cess_rate: cessRate.trim() || undefined,
      effective_from: effectiveFrom || null,
      effective_to: effectiveTo || null,
      ...(rate ? { is_active: isActive } : {}),
    });
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent size="lg">
        <DialogHeader
          title={rate ? "Edit tax rate" : "New tax rate"}
          description="Rates are percentages. The API stores them as fixed-scale decimals."
        />
        <DialogBody className="flex flex-col gap-4">
          <Field label="Name" required error={nameError}>
            <Input autoFocus value={name} onChange={(event) => setName(event.target.value)} placeholder="GST 18%" />
          </Field>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field label="Total rate" hint="e.g. 18.00" error={serverErrors.total_rate}>
              <Input className="figure" value={totalRate} onChange={(event) => setTotalRate(event.target.value)} placeholder="18.00" />
            </Field>
            <Field label="Cess rate" hint="Optional, e.g. 0.00" error={serverErrors.cess_rate}>
              <Input className="figure" value={cessRate} onChange={(event) => setCessRate(event.target.value)} placeholder="0.00" />
            </Field>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <Field label="CGST rate" error={serverErrors.cgst_rate}>
              <Input className="figure" value={cgstRate} onChange={(event) => setCgstRate(event.target.value)} placeholder="0.00" />
            </Field>
            <Field label="SGST rate" error={serverErrors.sgst_rate}>
              <Input className="figure" value={sgstRate} onChange={(event) => setSgstRate(event.target.value)} placeholder="0.00" />
            </Field>
            <Field label="IGST rate" error={serverErrors.igst_rate}>
              <Input className="figure" value={igstRate} onChange={(event) => setIgstRate(event.target.value)} placeholder="0.00" />
            </Field>
          </div>

          <p className="text-[12px] text-faint">{splitHint}</p>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field label="Effective from" hint="Optional" error={serverErrors.effective_from}>
              <Input type="date" value={effectiveFrom} onChange={(event) => setEffectiveFrom(event.target.value)} />
            </Field>
            <Field label="Effective to" hint="Optional" error={serverErrors.effective_to}>
              <Input type="date" value={effectiveTo} onChange={(event) => setEffectiveTo(event.target.value)} />
            </Field>
          </div>

          {rate && (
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
            {rate ? "Save changes" : "Create tax rate"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
