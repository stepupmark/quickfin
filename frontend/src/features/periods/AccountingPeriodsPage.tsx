import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Lock, MoreHorizontal } from "lucide-react";

import { StatusPill } from "@/components/ui/Badge";
import { Badge } from "@/components/ui/Badge";
import { IconButton } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { DataTable, type DataTableColumn } from "@/components/ui/DataTable";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/DropdownMenu";
import { EmptyState } from "@/components/ui/Feedback";
import { PageHeader } from "@/components/ui/PageHeader";
import { Pagination } from "@/components/ui/Pagination";
import { Select } from "@/components/ui/Select";
import { toast } from "@/components/ui/Toaster";
import { useAuth } from "@/features/auth/AuthProvider";
import { accountingPeriodsApi, financialYearsApi } from "@/features/periods/api";
import type { AccountingPeriod, PeriodStatus } from "@/lib/api/models";
import { qk } from "@/lib/api/queryKeys";
import { formatDate } from "@/lib/dates";
import { errorMessage } from "@/lib/errors";
import { useListView } from "@/hooks/useListView";
import { PERIOD_STATUS_OPTIONS, labelFor } from "@/lib/options";

const TRANSITIONS: PeriodStatus[] = ["OPEN", "SOFT_LOCKED", "LOCKED", "CLOSED"];

export default function AccountingPeriodsPage() {
  const { isAdmin } = useAuth();
  const queryClient = useQueryClient();
  const list = useListView();

  const years = useQuery({ queryKey: qk.financialYears.all(), queryFn: financialYearsApi.all });

  const periods = useQuery({
    queryKey: qk.accountingPeriods.list(list.params),
    queryFn: () => accountingPeriodsApi.list(list.params),
  });

  const setStatus = useMutation({
    mutationFn: ({ id, status }: { id: string; status: PeriodStatus }) => accountingPeriodsApi.setStatus(id, status),
    onSuccess: (updated) => {
      void queryClient.invalidateQueries({ queryKey: ["accounting-periods"] });
      toast.success("Period updated", `${updated.name} is now ${labelFor(PERIOD_STATUS_OPTIONS, updated.status)}.`);
    },
    onError: (error) => toast.error("Could not change the period", errorMessage(error)),
  });

  const yearOptions = [
    { value: "", label: "All financial years" },
    ...(years.data ?? []).map((year) => ({ value: year.id, label: year.name })),
  ];

  const columns: DataTableColumn<AccountingPeriod>[] = [
    {
      id: "name",
      header: "Period",
      cell: (row) => (
        <div>
          <div className="font-medium text-ink">{row.name}</div>
          <div className="text-[12px] text-faint">{row.financial_year_name}</div>
        </div>
      ),
    },
    {
      id: "range",
      header: "Window",
      cell: (row) => (
        <span className="text-ink-soft">
          {formatDate(row.period_start)} – {formatDate(row.period_end)}
        </span>
      ),
    },
    {
      id: "status",
      header: "Status",
      width: "10rem",
      cell: (row) => <StatusPill status={row.status} />,
    },
    {
      id: "posting",
      header: "Posting",
      width: "9rem",
      hideBelow: "md",
      cell: (row) =>
        row.is_open_for_posting ? <Badge tone="success">Open</Badge> : <Badge tone="neutral">Closed</Badge>,
    },
    {
      id: "locked",
      header: "Locked at",
      hideBelow: "lg",
      cell: (row) => <span className="text-muted">{row.locked_at ? formatDate(row.locked_at) : "—"}</span>,
    },
    {
      id: "actions",
      header: "",
      align: "right",
      width: "3.5rem",
      cell: (row) =>
        isAdmin ? (
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <IconButton label="Change period status" size="sm" variant="ghost">
                <MoreHorizontal />
              </IconButton>
            </DropdownMenuTrigger>
            <DropdownMenuContent>
              <DropdownMenuLabel>Set status to</DropdownMenuLabel>
              {TRANSITIONS.map((status) => (
                <DropdownMenuItem
                  key={status}
                  disabled={status === row.status}
                  onSelect={() => setStatus.mutate({ id: row.id, status })}
                >
                  {labelFor(PERIOD_STATUS_OPTIONS, status)}
                </DropdownMenuItem>
              ))}
              <DropdownMenuSeparator />
              <DropdownMenuItem disabled className="text-faint">
                Audit-logged change
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        ) : (
          <Lock className="ml-auto h-3.5 w-3.5 text-faint" />
        ),
    },
  ];

  return (
    <div className="flex flex-col gap-6 animate-fade-up">
      <PageHeader
        eyebrow="Setup"
        title="Accounting periods"
        description="The posting windows inside a financial year. Open the month you are working in; lock the months that are finished."
        toolbar={
          <>
            <Select
              className="w-56"
              value={list.filters.financial_year ?? ""}
              onValueChange={(value) => list.setFilter("financial_year", value)}
              options={yearOptions}
              emptyLabel="All financial years"
            />
            <Select
              className="w-44"
              value={list.filters.status ?? ""}
              onValueChange={(value) => list.setFilter("status", value)}
              options={[{ value: "", label: "All statuses" }, ...PERIOD_STATUS_OPTIONS]}
              emptyLabel="All statuses"
            />
          </>
        }
      />

      <Card className="overflow-hidden">
        <DataTable
          columns={columns}
          rows={periods.data?.results ?? []}
          getRowId={(row) => row.id}
          loading={periods.isLoading}
          empty={
            <EmptyState
              icon={<Lock />}
              title="No accounting periods"
              description="Create a financial year to generate its monthly periods."
            />
          }
        />
        {periods.data && periods.data.count > 0 && (
          <Pagination
            page={list.page}
            numPages={periods.data.num_pages}
            count={periods.data.count}
            pageSize={list.pageSize}
            onPageChange={list.setPage}
          />
        )}
      </Card>
    </div>
  );
}
