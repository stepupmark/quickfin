import { useQuery } from "@tanstack/react-query";
import { startOfMonth } from "date-fns";
import { ReceiptText } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { QueryBoundary } from "@/components/common/QueryBoundary";
import { ReportFrame } from "@/components/common/ReportFrame";
import { DateRangeBar, RangeNote } from "@/components/common/ReportFilters";
import { Badge, StatusPill } from "@/components/ui/Badge";
import { Card, CardBody } from "@/components/ui/Card";
import { DataTable, type DataTableColumn } from "@/components/ui/DataTable";
import { EmptyState } from "@/components/ui/Feedback";
import { Money } from "@/components/ui/MoneyText";
import { reportsApi } from "@/features/reports/api";
import type { RegisterRow } from "@/lib/api/models";
import { qk } from "@/lib/api/queryKeys";
import { formatDate, toISODate, todayISO } from "@/lib/dates";
import { SUPPLY_TYPE_LABELS, stateLabel } from "@/lib/options";

export default function PurchaseRegisterPage() {
  const [range, setRange] = useState({
    start: toISODate(startOfMonth(new Date())),
    end: todayISO(),
  });
  const params = { start: range.start || undefined, end: range.end || undefined };

  const query = useQuery({
    queryKey: qk.reports.purchaseRegister(params),
    queryFn: () => reportsApi.purchaseRegister(params),
  });

  const columns: DataTableColumn<RegisterRow>[] = [
    {
      id: "kind",
      header: "Kind",
      width: "7rem",
      cell: (row) => (
        <Badge tone={row.kind === "DEBIT_NOTE" ? "warning" : "accent"}>
          {row.kind === "DEBIT_NOTE" ? "Debit note" : "Bill"}
        </Badge>
      ),
    },
    {
      id: "number",
      header: "Number",
      width: "9rem",
      cell: (row) => (
        <Link
          to={`${row.kind === "DEBIT_NOTE" ? "/purchases/debit-notes" : "/purchases/bills"}/${row.document_id}`}
          className="figure text-[12.5px] text-primary hover:underline"
        >
          {row.number}
        </Link>
      ),
    },
    {
      id: "date",
      header: "Date",
      width: "8rem",
      cell: (row) => <span className="text-muted">{formatDate(row.document_date)}</span>,
    },
    {
      id: "party",
      header: "Party",
      cell: (row) => (
        <div className="min-w-0">
          <div className="text-ink-soft">{row.party_name}</div>
          {row.party_gstin && <div className="figure text-[11.5px] text-faint">{row.party_gstin}</div>}
        </div>
      ),
    },
    {
      id: "place",
      header: "Place of supply",
      width: "11rem",
      hideBelow: "lg",
      cell: (row) => <span className="text-muted">{stateLabel(row.place_of_supply)}</span>,
    },
    {
      id: "supply",
      header: "Supply",
      width: "7.5rem",
      hideBelow: "md",
      cell: (row) => <span className="text-muted">{SUPPLY_TYPE_LABELS[row.supply_type]}</span>,
    },
    {
      id: "taxable",
      header: "Taxable",
      align: "right",
      cell: (row) => <Money value={row.taxable_value} symbol={false} dimZero />,
    },
    { id: "cgst", header: "CGST", align: "right", cell: (row) => <Money value={row.cgst} symbol={false} dimZero /> },
    { id: "sgst", header: "SGST", align: "right", cell: (row) => <Money value={row.sgst} symbol={false} dimZero /> },
    { id: "igst", header: "IGST", align: "right", cell: (row) => <Money value={row.igst} symbol={false} dimZero /> },
    {
      id: "cess",
      header: "Cess",
      align: "right",
      hideBelow: "xl",
      cell: (row) => <Money value={row.cess} symbol={false} dimZero />,
    },
    {
      id: "grand",
      header: "Grand total",
      align: "right",
      cell: (row) => <Money value={row.grand_total} symbol={false} dimZero />,
    },
    { id: "status", header: "Status", width: "8rem", cell: (row) => <StatusPill status={row.status} /> },
  ];

  return (
    <ReportFrame
      eyebrow="Reports"
      title="Purchase register"
      description="Every purchase bill and debit note in the period, with input tax broken out per document."
      toolbar={<DateRangeBar value={range} onChange={setRange} />}
    >
      <QueryBoundary query={query} loadingLabel="Gathering purchase documents…">
        {(data) => (
          <div className="flex flex-col gap-4">
            <RangeNote start={data.start} end={data.end} />

            <Card>
              <CardBody className="flex flex-wrap items-center justify-between gap-3 py-3">
                <span className="text-[13px] text-muted">
                  <span className="figure text-ink">{data.count}</span> document
                  {data.count === 1 ? "" : "s"} in this period
                </span>
                <span className="text-[13px] text-muted">
                  Grand total <Money value={data.totals.grand_total} className="ml-1 font-semibold text-ink" />
                </span>
              </CardBody>
            </Card>

            <Card className="overflow-hidden">
              <DataTable
                columns={columns}
                rows={data.rows}
                getRowId={(row) => `${row.kind}-${row.document_id}`}
                dense
                empty={
                  <EmptyState
                    icon={<ReceiptText />}
                    title="No purchase documents"
                    description="There are no bills or debit notes in the selected period."
                  />
                }
                footer={
                  <tr>
                    <td
                      colSpan={6}
                      className="px-3 py-2.5 text-[11px] font-semibold uppercase tracking-[0.1em] text-muted"
                    >
                      Totals
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <Money value={data.totals.taxable_value} symbol={false} />
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <Money value={data.totals.cgst} symbol={false} />
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <Money value={data.totals.sgst} symbol={false} />
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <Money value={data.totals.igst} symbol={false} />
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <Money value={data.totals.cess} symbol={false} />
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <Money value={data.totals.grand_total} symbol={false} />
                    </td>
                    <td className="px-3 py-2.5" />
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
