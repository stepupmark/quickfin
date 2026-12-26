import { useQuery } from "@tanstack/react-query";
import { startOfMonth } from "date-fns";
import { Scale } from "lucide-react";
import { useState } from "react";

import { QueryBoundary } from "@/components/common/QueryBoundary";
import { ReportFrame } from "@/components/common/ReportFrame";
import { DateRangeBar, RangeNote } from "@/components/common/ReportFilters";
import { Card } from "@/components/ui/Card";
import { DataTable, type DataTableColumn } from "@/components/ui/DataTable";
import { Alert, EmptyState } from "@/components/ui/Feedback";
import { Money } from "@/components/ui/MoneyText";
import { reportsApi } from "@/features/reports/api";
import type { TrialBalanceLine } from "@/lib/api/models";
import { qk } from "@/lib/api/queryKeys";
import { toISODate, todayISO } from "@/lib/dates";
import { ACCOUNT_TYPE_LABELS } from "@/lib/options";

export default function TrialBalancePage() {
  const [range, setRange] = useState({
    start: toISODate(startOfMonth(new Date())),
    end: todayISO(),
  });
  const params = { start: range.start || undefined, end: range.end || undefined };

  const query = useQuery({
    queryKey: qk.reports.trialBalance(params),
    queryFn: () => reportsApi.trialBalance(params),
  });

  const columns: DataTableColumn<TrialBalanceLine>[] = [
    {
      id: "code",
      header: "Code",
      width: "7rem",
      cell: (row) => <span className="figure text-[12.5px] text-muted">{row.code}</span>,
    },
    {
      id: "account",
      header: "Account",
      cell: (row) => (
        <div className="min-w-0">
          <div className="text-ink-soft">{row.name}</div>
          <div className="text-[12px] text-faint">{ACCOUNT_TYPE_LABELS[row.account_type]}</div>
        </div>
      ),
    },
    {
      id: "debit_total",
      header: "Debit total",
      align: "right",
      cell: (row) => <Money value={row.debit_total} symbol={false} tone="debit" dimZero />,
    },
    {
      id: "credit_total",
      header: "Credit total",
      align: "right",
      cell: (row) => <Money value={row.credit_total} symbol={false} tone="credit" dimZero />,
    },
    {
      id: "net_debit",
      header: "Net debit",
      align: "right",
      cell: (row) => <Money value={row.net_debit} symbol={false} tone="debit" dimZero />,
    },
    {
      id: "net_credit",
      header: "Net credit",
      align: "right",
      cell: (row) => <Money value={row.net_credit} symbol={false} tone="credit" dimZero />,
    },
    {
      id: "balance",
      header: "Balance",
      align: "right",
      cell: (row) => <Money value={row.balance} symbol={false} />,
    },
  ];

  return (
    <ReportFrame
      eyebrow="Reports"
      title="Trial balance"
      description="Every account's debit and credit totals for the period, and the net that carries into the balance sheet."
      toolbar={<DateRangeBar value={range} onChange={setRange} endLabel="As on" />}
    >
      <QueryBoundary query={query} loadingLabel="Balancing the trial balance…">
        {(data) => (
          <div className="flex flex-col gap-4">
            <RangeNote asOf={data.as_of} />

            <Alert
              tone={data.is_balanced ? "success" : "danger"}
              title={data.is_balanced ? "The books balance" : "The books do not balance"}
            >
              {data.is_balanced
                ? "Total debits equal total credits across all accounts."
                : "Total debits and total credits differ — review the postings before closing the period."}
            </Alert>

            <Card className="overflow-hidden">
              <DataTable
                columns={columns}
                rows={data.lines}
                getRowId={(row) => row.account_id}
                empty={
                  <EmptyState
                    icon={<Scale />}
                    title="No accounts in this period"
                    description="There are no balances to show for the selected dates."
                  />
                }
                footer={
                  <tr>
                    <td className="px-3 py-2.5" />
                    <td className="px-3 py-2.5 text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">
                      Totals
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <Money value={data.total_debit} symbol={false} tone="debit" />
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <Money value={data.total_credit} symbol={false} tone="credit" />
                    </td>
                    <td colSpan={3} className="px-3 py-2.5" />
                  </tr>
                }
              />
            </Card>
          </div>
        )}
      </QueryBoundary>
    </ReportFrame>
  );
}
