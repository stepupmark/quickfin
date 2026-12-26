import { useQuery } from "@tanstack/react-query";
import { Users } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { QueryBoundary } from "@/components/common/QueryBoundary";
import { ReportFrame } from "@/components/common/ReportFrame";
import { DateRangeBar, RangeNote } from "@/components/common/ReportFilters";
import { Card, StatTile } from "@/components/ui/Card";
import { DataTable, type DataTableColumn } from "@/components/ui/DataTable";
import { EmptyState } from "@/components/ui/Feedback";
import { Money } from "@/components/ui/MoneyText";
import { reportsApi } from "@/features/reports/api";
import type { AgingParty } from "@/lib/api/models";
import { qk } from "@/lib/api/queryKeys";
import { todayISO } from "@/lib/dates";

export default function ReceivablesAgingPage() {
  const [range, setRange] = useState({ start: "", end: todayISO() });
  const params = { as_of: range.end || undefined };

  const query = useQuery({
    queryKey: qk.reports.receivablesAging(params),
    queryFn: () => reportsApi.receivablesAging(params),
  });

  const columns: DataTableColumn<AgingParty>[] = [
    {
      id: "party",
      header: "Customer",
      cell: (row) => (
        <Link
          to={`/reports/party-statement?party_type=CUSTOMER&party_id=${row.party_id}`}
          className="text-ink-soft hover:text-primary hover:underline"
        >
          {row.party_name}
        </Link>
      ),
    },
    {
      id: "days_0_30",
      header: "0–30",
      align: "right",
      cell: (row) => <Money value={row.days_0_30} symbol={false} dimZero />,
    },
    {
      id: "days_31_60",
      header: "31–60",
      align: "right",
      cell: (row) => <Money value={row.days_31_60} symbol={false} dimZero />,
    },
    {
      id: "days_61_90",
      header: "61–90",
      align: "right",
      cell: (row) => <Money value={row.days_61_90} symbol={false} dimZero />,
    },
    {
      id: "days_over_90",
      header: "90+",
      align: "right",
      cell: (row) => <Money value={row.days_over_90} symbol={false} tone="danger" dimZero />,
    },
    {
      id: "total",
      header: "Total",
      align: "right",
      cell: (row) => <Money value={row.total} symbol={false} />,
    },
  ];

  return (
    <ReportFrame
      eyebrow="Reports"
      title="Receivables aging"
      description="How much each customer owes, bucketed by how long the balance has been outstanding."
      toolbar={<DateRangeBar value={range} onChange={setRange} asOfOnly endLabel="As on" />}
    >
      <QueryBoundary query={query} loadingLabel="Ageing the receivables…">
        {(data) => (
          <div className="flex flex-col gap-4">
            <RangeNote asOf={data.as_of} />

            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
              <StatTile label="0–30 days" value={<Money value={data.bucket_totals.days_0_30} />} />
              <StatTile label="31–60 days" value={<Money value={data.bucket_totals.days_31_60} />} />
              <StatTile label="61–90 days" value={<Money value={data.bucket_totals.days_61_90} />} />
              <StatTile
                label="90+ days"
                tone="danger"
                value={<Money value={data.bucket_totals.days_over_90} />}
              />
              <StatTile label="Total receivable" tone="primary" value={<Money value={data.total} />} />
            </div>

            <Card className="overflow-hidden">
              <DataTable
                columns={columns}
                rows={data.parties}
                getRowId={(row) => row.party_id}
                empty={
                  <EmptyState
                    icon={<Users />}
                    title="Nothing outstanding"
                    description="No customer balances are open as on this date."
                  />
                }
                footer={
                  <tr>
                    <td className="px-3 py-2.5 text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">
                      Totals
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <Money value={data.bucket_totals.days_0_30} symbol={false} />
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <Money value={data.bucket_totals.days_31_60} symbol={false} />
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <Money value={data.bucket_totals.days_61_90} symbol={false} />
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <Money value={data.bucket_totals.days_over_90} symbol={false} />
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <Money value={data.total} symbol={false} />
                    </td>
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
