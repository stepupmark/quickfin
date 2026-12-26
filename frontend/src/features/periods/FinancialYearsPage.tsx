import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarRange, Plus } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { StatusPill } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Checkbox } from "@/components/ui/Checkbox";
import { DataTable, type DataTableColumn } from "@/components/ui/DataTable";
import { Dialog, DialogBody, DialogContent, DialogFooter, DialogHeader } from "@/components/ui/Dialog";
import { Alert, EmptyState } from "@/components/ui/Feedback";
import { Field } from "@/components/ui/Field";
import { Input } from "@/components/ui/Input";
import { PageHeader } from "@/components/ui/PageHeader";
import { toast } from "@/components/ui/Toaster";
import { financialYearsApi } from "@/features/periods/api";
import type { FinancialYear } from "@/lib/api/models";
import { qk } from "@/lib/api/queryKeys";
import { formatDate, fiscalYearLabel, todayISO } from "@/lib/dates";
import { errorMessage, fieldErrors } from "@/lib/errors";

const schema = z
  .object({
    name: z.string().min(1, "Name the financial year."),
    start_date: z.string().min(1, "Choose a start date."),
    end_date: z.string().min(1, "Choose an end date."),
    generate_periods: z.boolean(),
  })
  .refine((value) => value.end_date > value.start_date, {
    message: "The end date must fall after the start date.",
    path: ["end_date"],
  });

type FormValues = z.infer<typeof schema>;

export default function FinancialYearsPage() {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);

  const years = useQuery({ queryKey: qk.financialYears.all(), queryFn: financialYearsApi.all });

  const createYear = useMutation({
    mutationFn: financialYearsApi.create,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["financial-years"] });
      void queryClient.invalidateQueries({ queryKey: ["accounting-periods"] });
      toast.success("Financial year created", "Its accounting periods were generated.");
      setOpen(false);
    },
    onError: (error) => toast.error("Could not create financial year", errorMessage(error)),
  });

  const columns: DataTableColumn<FinancialYear>[] = [
    {
      id: "name",
      header: "Financial year",
      cell: (row) => (
        <div>
          <div className="font-medium text-ink">{row.name}</div>
          <div className="text-[12px] text-faint">{fiscalYearLabel(row.start_date)}</div>
        </div>
      ),
    },
    { id: "start", header: "Starts", cell: (row) => <span className="text-ink-soft">{formatDate(row.start_date)}</span> },
    { id: "end", header: "Ends", cell: (row) => <span className="text-ink-soft">{formatDate(row.end_date)}</span> },
    {
      id: "status",
      header: "Status",
      width: "9rem",
      cell: (row) => <StatusPill status={row.is_closed ? "closed" : "open"} />,
    },
    {
      id: "closed_at",
      header: "Closed on",
      hideBelow: "md",
      cell: (row) => <span className="text-muted">{row.is_closed ? formatDate(row.closed_at) : "—"}</span>,
    },
  ];

  return (
    <div className="flex flex-col gap-6 animate-fade-up">
      <PageHeader
        eyebrow="Setup"
        title="Financial years"
        description="A financial year bounds the books. Creating one generates its twelve accounting periods, which you then lock as the year progresses."
        actions={
          <Button variant="primary" leftIcon={<Plus />} onClick={() => setOpen(true)}>
            New financial year
          </Button>
        }
      />

      <Alert tone="info" title="Periods are the lock">
        Entries can only be posted into an <strong>open</strong> accounting period. Locking a period is how you
        close a month — reversals remain possible, but new postings do not.
      </Alert>

      <Card className="overflow-hidden">
        <DataTable
          columns={columns}
          rows={years.data ?? []}
          getRowId={(row) => row.id}
          loading={years.isLoading}
          empty={
            <EmptyState
              icon={<CalendarRange />}
              title="No financial year yet"
              description="Create one before you post anything — the ledger needs a period to live in."
              action={
                <Button variant="primary" leftIcon={<Plus />} onClick={() => setOpen(true)}>
                  New financial year
                </Button>
              }
            />
          }
        />
      </Card>

      <CreateYearDialog
        open={open}
        onOpenChange={setOpen}
        submitting={createYear.isPending}
        serverErrors={fieldErrors(createYear.error)}
        onSubmit={(values) => createYear.mutate(values)}
      />
    </div>
  );
}

function CreateYearDialog({
  open,
  onOpenChange,
  submitting,
  serverErrors,
  onSubmit,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  submitting: boolean;
  serverErrors: Record<string, string>;
  onSubmit: (values: FormValues) => void;
}) {
  const { register, handleSubmit, setValue, watch, reset, formState } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { name: "FY 2025-26", start_date: "2025-04-01", end_date: "2026-03-31", generate_periods: true },
  });
  const generatePeriods = watch("generate_periods");

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!next) reset();
        onOpenChange(next);
      }}
    >
      <DialogContent size="md">
        <DialogHeader title="New financial year" description="Indian financial years run 1 April to 31 March." />
        <form onSubmit={handleSubmit((values) => onSubmit(values))}>
          <DialogBody className="flex flex-col gap-4">
            <Field label="Name" required error={formState.errors.name?.message ?? serverErrors.name}>
              <Input autoFocus placeholder="FY 2025-26" {...register("name")} />
            </Field>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <Field label="Start date" required error={formState.errors.start_date?.message}>
                <Input type="date" {...register("start_date")} />
              </Field>
              <Field label="End date" required error={formState.errors.end_date?.message}>
                <Input type="date" max={todayISO()} {...register("end_date")} />
              </Field>
            </div>

            <label className="flex items-start gap-2.5 rounded-md border border-line bg-surface-muted px-3 py-2.5">
              <Checkbox
                className="mt-0.5"
                checked={generatePeriods}
                onCheckedChange={(checked) => setValue("generate_periods", checked === true)}
              />
              <span className="text-[13px] text-ink-soft">
                Generate the twelve monthly accounting periods
                <span className="block text-[12px] text-faint">Recommended — you can lock them as each month closes.</span>
              </span>
            </label>
          </DialogBody>
          <DialogFooter>
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)} disabled={submitting}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" loading={submitting}>
              Create year
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
