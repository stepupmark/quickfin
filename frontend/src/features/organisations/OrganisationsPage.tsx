import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, Plus } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { DataTable, type DataTableColumn } from "@/components/ui/DataTable";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Dialog, DialogBody, DialogContent, DialogFooter, DialogHeader } from "@/components/ui/Dialog";
import { EmptyState } from "@/components/ui/Feedback";
import { Field } from "@/components/ui/Field";
import { Input } from "@/components/ui/Input";
import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import { toast } from "@/components/ui/Toaster";
import { useAuth } from "@/features/auth/AuthProvider";
import { organizationsApi } from "@/features/organisations/api";
import type { Organization } from "@/lib/api/models";
import { qk } from "@/lib/api/queryKeys";
import { formatDate } from "@/lib/dates";
import { errorMessage, fieldErrors } from "@/lib/errors";
import { INDIAN_STATES, ORGANIZATION_TYPE_LABELS, ORGANIZATION_TYPE_OPTIONS, stateLabel } from "@/lib/options";

const schema = z.object({
  name: z.string().min(1, "Give the company a name."),
  legal_name: z.string().optional(),
  organization_type: z.enum(["STANDALONE", "CA_FIRM"]),
  state_code: z.string().min(1, "Choose the state."),
  gstin: z.string().optional(),
  pan: z.string().optional(),
  base_currency: z.string().min(1, "Currency is required."),
});

type FormValues = z.infer<typeof schema>;

export default function OrganisationsPage() {
  const queryClient = useQueryClient();
  const { activeOrganizationId, switchOrganization } = useAuth();
  const [open, setOpen] = useState(false);

  const organizations = useQuery({ queryKey: qk.organizations.all(), queryFn: organizationsApi.list });

  const createOrg = useMutation({
    mutationFn: organizationsApi.create,
    onSuccess: (created) => {
      void queryClient.invalidateQueries({ queryKey: qk.organizations.all() });
      toast.success("Company created", `${created.name} is now on the books.`);
      setOpen(false);
    },
    onError: (error) => toast.error("Could not create company", errorMessage(error)),
  });

  const switchTo = useMutation({
    mutationFn: (id: string) => switchOrganization(id),
    onSuccess: () => toast.success("Switched company"),
    onError: (error) => toast.error("Could not switch", errorMessage(error)),
  });

  const columns: DataTableColumn<Organization>[] = [
    {
      id: "name",
      header: "Company",
      cell: (row) => (
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span className="font-medium text-ink">{row.name}</span>
            {row.id === activeOrganizationId && <Badge tone="primary">Active</Badge>}
          </div>
          {row.legal_name && row.legal_name !== row.name && (
            <div className="truncate text-[12px] text-faint">{row.legal_name}</div>
          )}
        </div>
      ),
    },
    {
      id: "type",
      header: "Type",
      width: "10rem",
      cell: (row) => <span className="text-muted">{ORGANIZATION_TYPE_LABELS[row.organization_type] ?? row.organization_type}</span>,
    },
    {
      id: "state",
      header: "State",
      hideBelow: "md",
      cell: (row) => <span className="text-muted">{stateLabel(row.state_code)}</span>,
    },
    {
      id: "gstin",
      header: "GSTIN",
      hideBelow: "lg",
      cell: (row) => <span className="figure text-[12.5px] text-ink-soft">{row.gstin || "—"}</span>,
    },
    {
      id: "currency",
      header: "Currency",
      hideBelow: "lg",
      cell: (row) => <span className="figure text-[12.5px] text-muted">{row.base_currency}</span>,
    },
    {
      id: "created",
      header: "Created",
      hideBelow: "xl",
      cell: (row) => <span className="text-muted">{formatDate(row.created_at)}</span>,
    },
    {
      id: "actions",
      header: "",
      align: "right",
      width: "9rem",
      cell: (row) =>
        row.id === activeOrganizationId ? (
          <span className="text-[12px] text-faint">Signed in here</span>
        ) : (
          <Button size="sm" variant="outline" onClick={() => switchTo.mutate(row.id)} loading={switchTo.isPending}>
            Switch to
          </Button>
        ),
    },
  ];

  return (
    <div className="flex flex-col gap-6 animate-fade-up">
      <PageHeader
        eyebrow="Setup"
        title="Organisations"
        description="Every company whose books you can open. A CA firm sees each client here; a standalone business usually has just one."
        actions={
          <Button variant="primary" leftIcon={<Plus />} onClick={() => setOpen(true)}>
            New organisation
          </Button>
        }
      />

      <Card>
        <DataTable
          columns={columns}
          rows={organizations.data ?? []}
          getRowId={(row) => row.id}
          loading={organizations.isLoading}
          empty={
            <EmptyState
              icon={<Building2 />}
              title="No organisations yet"
              description="Create your first company to start keeping books."
              action={
                <Button variant="primary" leftIcon={<Plus />} onClick={() => setOpen(true)}>
                  New organisation
                </Button>
              }
            />
          }
        />
      </Card>

      <OrganisationDialog
        open={open}
        onOpenChange={setOpen}
        submitting={createOrg.isPending}
        serverErrors={fieldErrors(createOrg.error)}
        onSubmit={(values) => createOrg.mutate(values)}
      />
    </div>
  );
}

interface DialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  submitting: boolean;
  serverErrors: Record<string, string>;
  onSubmit: (values: FormValues) => void;
}

function OrganisationDialog({ open, onOpenChange, submitting, serverErrors, onSubmit }: DialogProps) {
  const {
    register,
    handleSubmit,
    setValue,
    watch,
    reset,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: "",
      legal_name: "",
      organization_type: "STANDALONE",
      state_code: "27",
      gstin: "",
      pan: "",
      base_currency: "INR",
    },
  });

  const organizationType = watch("organization_type");
  const stateCode = watch("state_code");

  function submit(values: FormValues) {
    onSubmit(values);
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!next) reset();
        onOpenChange(next);
      }}
    >
      <DialogContent size="md">
        <DialogHeader
          title="New organisation"
          description="Only the name is required. GST details can be filled in later."
        />
        <form onSubmit={handleSubmit(submit)}>
          <DialogBody className="flex flex-col gap-4">
            <Field label="Company name" required error={errors.name?.message ?? serverErrors.name}>
              <Input autoFocus placeholder="Acme Traders Pvt Ltd" aria-invalid={!!errors.name} {...register("name")} />
            </Field>

            <Field label="Legal name" hint="Optional. Printed on documents when set." error={serverErrors.legal_name}>
              <Input placeholder="Acme Traders Private Limited" {...register("legal_name")} />
            </Field>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <Field label="Business type">
                <Select
                  value={organizationType}
                  onValueChange={(value) => setValue("organization_type", value as "STANDALONE" | "CA_FIRM")}
                  options={ORGANIZATION_TYPE_OPTIONS}
                />
              </Field>

              <Field label="State" required error={errors.state_code?.message}>
                <Select value={stateCode} onValueChange={(value) => setValue("state_code", value)} options={INDIAN_STATES} />
              </Field>

              <Field label="GSTIN" error={serverErrors.gstin}>
                <Input placeholder="27AAAAA0000A1Z5" {...register("gstin")} />
              </Field>

              <Field label="PAN" error={serverErrors.pan}>
                <Input placeholder="AAAAA0000A" {...register("pan")} />
              </Field>
            </div>

            <Field label="Base currency" hint="Defaults to INR." error={errors.base_currency?.message}>
              <Input className="figure" {...register("base_currency")} />
            </Field>
          </DialogBody>

          <DialogFooter>
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)} disabled={submitting}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" loading={submitting}>
              Create company
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
