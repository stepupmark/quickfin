import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Boxes, MoreHorizontal, Plus } from "lucide-react";
import { useState } from "react";

import { TaxRateSelect } from "@/components/common/selects";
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
import { hsnCodesApi, type HsnCodePayload } from "@/features/gst/api";
import type { HsnCode, HsnCodeType } from "@/lib/api/models";
import { qk } from "@/lib/api/queryKeys";
import { errorMessage, fieldErrors } from "@/lib/errors";
import { formatRate } from "@/lib/money";
import { useListView } from "@/hooks/useListView";
import { HSN_CODE_TYPE_LABELS, HSN_CODE_TYPE_OPTIONS } from "@/lib/options";

const TYPE_TONES: Record<HsnCodeType, "info" | "accent"> = {
  GOODS: "info",
  SERVICE: "accent",
};

export default function HsnCodesPage() {
  const { canWrite } = useAuth();
  const queryClient = useQueryClient();
  const list = useListView({ initialPageSize: 50 });

  const [editing, setEditing] = useState<HsnCode | null>(null);
  const [creating, setCreating] = useState(false);
  const [pendingDeactivate, setPendingDeactivate] = useState<HsnCode | null>(null);

  const codes = useQuery({
    queryKey: qk.hsnCodes.list(list.params),
    queryFn: () => hsnCodesApi.list(list.params),
  });

  function invalidate() {
    void queryClient.invalidateQueries({ queryKey: ["hsn-codes"] });
  }

  const createCode = useMutation({
    mutationFn: hsnCodesApi.create,
    onSuccess: (created) => {
      invalidate();
      toast.success("HSN/SAC code created", created.code);
      setCreating(false);
    },
    onError: (error) => toast.error("Could not create code", errorMessage(error)),
  });

  const updateCode = useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: HsnCodePayload }) => hsnCodesApi.update(id, payload),
    onSuccess: () => {
      invalidate();
      toast.success("HSN/SAC code updated");
      setEditing(null);
    },
    onError: (error) => toast.error("Could not update code", errorMessage(error)),
  });

  const deactivate = useMutation({
    mutationFn: (id: string) => hsnCodesApi.deactivate(id),
    onSuccess: () => {
      invalidate();
      toast.success("HSN/SAC code deactivated", "It can no longer be chosen on new lines.");
      setPendingDeactivate(null);
    },
    onError: (error) => toast.error("Could not deactivate", errorMessage(error)),
  });

  const columns: DataTableColumn<HsnCode>[] = [
    {
      id: "code",
      header: "Code",
      width: "9rem",
      cell: (row) => <span className="figure text-[12.5px] text-ink">{row.code}</span>,
    },
    {
      id: "code_type",
      header: "Type",
      width: "8rem",
      cell: (row) => <Badge tone={TYPE_TONES[row.code_type]}>{HSN_CODE_TYPE_LABELS[row.code_type]}</Badge>,
    },
    {
      id: "description",
      header: "Description",
      cell: (row) => <span className="text-ink-soft">{row.description || "—"}</span>,
    },
    {
      id: "default_tax_rate",
      header: "Default tax rate",
      align: "right",
      width: "10rem",
      hideBelow: "md",
      cell: (row) => (
        <span className="figure text-ink-soft">
          {row.default_tax_rate_name ?? formatRate(row.default_tax_rate)}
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
              <IconButton label="HSN/SAC code actions" size="sm" variant="ghost">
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

  const rows: HsnCode[] = codes.data?.results ?? [];

  return (
    <div className="flex flex-col gap-6 animate-fade-up">
      <PageHeader
        eyebrow="Masters"
        title="HSN / SAC codes"
        description="Goods use HSN codes and services use SAC codes. Each code can carry a default tax rate so lines are filled in for you."
        actions={
          canWrite && (
            <Button variant="primary" leftIcon={<Plus />} onClick={() => setCreating(true)}>
              New code
            </Button>
          )
        }
        toolbar={
          <>
            <Input
              className="w-64"
              placeholder="Search by code or description…"
              value={list.search}
              onChange={(event) => list.setSearch(event.target.value)}
            />
            <Select
              className="w-44"
              value={list.filters.code_type ?? ""}
              onValueChange={(value) => list.setFilter("code_type", value)}
              options={[{ value: "", label: "All types" }, ...HSN_CODE_TYPE_OPTIONS]}
              emptyLabel="All types"
            />
          </>
        }
      />

      <Card className="overflow-hidden">
        <DataTable
          columns={columns}
          rows={rows}
          getRowId={(row) => row.id}
          loading={codes.isLoading}
          empty={
            <EmptyState
              icon={<Boxes />}
              title="No HSN/SAC codes yet"
              description="Add the codes you bill under, and a default tax rate, so you can pick them on invoices and bills."
              action={
                canWrite && (
                  <Button variant="primary" leftIcon={<Plus />} onClick={() => setCreating(true)}>
                    New code
                  </Button>
                )
              }
            />
          }
        />
        {codes.data && codes.data.count > 0 && (
          <Pagination
            page={list.page}
            numPages={codes.data.num_pages}
            count={codes.data.count}
            pageSize={list.pageSize}
            onPageChange={list.setPage}
            onPageSizeChange={list.setPageSize}
          />
        )}
      </Card>

      <HsnCodeDialog
        key={editing ? editing.id : creating ? "new" : "closed"}
        open={creating || !!editing}
        code={editing}
        submitting={createCode.isPending || updateCode.isPending}
        serverErrors={fieldErrors(editing ? updateCode.error : createCode.error)}
        onOpenChange={(open) => {
          if (!open) {
            setCreating(false);
            setEditing(null);
          }
        }}
        onSubmit={(payload) => {
          if (editing) updateCode.mutate({ id: editing.id, payload });
          else createCode.mutate(payload);
        }}
      />

      <ConfirmDialog
        open={!!pendingDeactivate}
        onOpenChange={(open) => !open && setPendingDeactivate(null)}
        title="Deactivate this code?"
        description="It stays on old documents, but cannot be chosen on new lines."
        confirmLabel="Deactivate"
        tone="danger"
        loading={deactivate.isPending}
        onConfirm={() => pendingDeactivate && deactivate.mutate(pendingDeactivate.id)}
      />
    </div>
  );
}

function HsnCodeDialog({
  open,
  code,
  submitting,
  serverErrors,
  onOpenChange,
  onSubmit,
}: {
  open: boolean;
  code: HsnCode | null;
  submitting: boolean;
  serverErrors: Record<string, string>;
  onOpenChange: (open: boolean) => void;
  onSubmit: (payload: HsnCodePayload) => void;
}) {
  const [codeValue, setCodeValue] = useState(code?.code ?? "");
  const [codeType, setCodeType] = useState<HsnCodeType>(code?.code_type ?? "GOODS");
  const [description, setDescription] = useState(code?.description ?? "");
  const [defaultTaxRate, setDefaultTaxRate] = useState(code?.default_tax_rate ?? "");
  const [isActive, setIsActive] = useState(code?.is_active ?? true);
  const [touched, setTouched] = useState(false);

  const codeError = touched && !codeValue.trim() ? "Give the code a value." : serverErrors.code;

  function submit() {
    setTouched(true);
    if (!codeValue.trim()) return;
    onSubmit({
      code: codeValue.trim(),
      code_type: codeType,
      description: description.trim() || undefined,
      default_tax_rate: defaultTaxRate || null,
      ...(code ? { is_active: isActive } : {}),
    });
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent size="md">
        <DialogHeader
          title={code ? "Edit HSN/SAC code" : "New HSN/SAC code"}
          description="Goods use HSN codes; services use SAC codes."
        />
        <DialogBody className="flex flex-col gap-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field label="Code" required error={codeError}>
              <Input
                autoFocus
                className="figure"
                value={codeValue}
                onChange={(event) => setCodeValue(event.target.value)}
                placeholder="9983"
              />
            </Field>
            <Field label="Type" required error={serverErrors.code_type}>
              <Select
                value={codeType}
                onValueChange={(value) => setCodeType(value as HsnCodeType)}
                options={HSN_CODE_TYPE_OPTIONS}
              />
            </Field>
          </div>

          <Field label="Description" hint="Optional" error={serverErrors.description}>
            <Textarea rows={2} value={description} onChange={(event) => setDescription(event.target.value)} />
          </Field>

          <Field label="Default tax rate" hint="Optional" error={serverErrors.default_tax_rate}>
            <TaxRateSelect
              value={defaultTaxRate}
              onChange={setDefaultTaxRate}
              placeholder="No default rate"
            />
          </Field>

          {code && (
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
            {code ? "Save changes" : "Create code"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
