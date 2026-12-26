import { useQuery } from "@tanstack/react-query";
import { startOfMonth } from "date-fns";
import { useState } from "react";

import { QueryBoundary } from "@/components/common/QueryBoundary";
import { ReportFrame } from "@/components/common/ReportFrame";
import { DateRangeBar, RangeNote } from "@/components/common/ReportFilters";
import { Card, CardHeader, CardTitle } from "@/components/ui/Card";
import { DataTable, type DataTableColumn } from "@/components/ui/DataTable";
import { EmptyState } from "@/components/ui/Feedback";
import { Money, Quantity } from "@/components/ui/MoneyText";
import { reportsApi } from "@/features/reports/api";
import type { Gstr1B2BRow, Gstr1Hsn, Gstr1RateWise, Gstr1Totals } from "@/lib/api/models";
import { qk } from "@/lib/api/queryKeys";
import { formatDate, toISODate, todayISO } from "@/lib/dates";
import { SUPPLY_TYPE_LABELS, stateLabel } from "@/lib/options";

function B2bTotalsRow({ totals }: { totals: Gstr1Totals }) {
  return (
    <tr>
      <td colSpan={6} className="px-3 py-2.5 text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">
        Totals
      </td>
      <td className="px-3 py-2.5 text-right">
        <Money value={totals.invoice_value} symbol={false} />
      </td>
      <td className="px-3 py-2.5 text-right">
        <Money value={totals.taxable_value} symbol={false} />
      </td>
      <td className="px-3 py-2.5 text-right">
        <Money value={totals.cgst} symbol={false} />
      </td>
      <td className="px-3 py-2.5 text-right">
        <Money value={totals.sgst} symbol={false} />
      </td>
      <td className="px-3 py-2.5 text-right">
        <Money value={totals.igst} symbol={false} />
      </td>
      <td className="px-3 py-2.5 text-right">
        <Money value={totals.cess} symbol={false} />
      </td>
    </tr>
  );
}

const B2B_COLUMNS: DataTableColumn<Gstr1B2BRow>[] = [
  {
    id: "invoice_number",
    header: "Invoice number",
    width: "10rem",
    cell: (row) => <span className="figure text-[12.5px] text-ink-soft">{row.invoice_number}</span>,
  },
  {
    id: "invoice_date",
    header: "Date",
    width: "8rem",
    cell: (row) => <span className="text-muted">{formatDate(row.invoice_date)}</span>,
  },
  {
    id: "party_gstin",
    header: "GSTIN",
    width: "10rem",
    hideBelow: "md",
    cell: (row) => <span className="figure text-[12px] text-muted">{row.party_gstin}</span>,
  },
  { id: "party_name", header: "Party", cell: (row) => <span className="text-ink-soft">{row.party_name}</span> },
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
    hideBelow: "lg",
    cell: (row) => <span className="text-muted">{SUPPLY_TYPE_LABELS[row.supply_type]}</span>,
  },
  {
    id: "invoice_value",
    header: "Invoice value",
    align: "right",
    cell: (row) => <Money value={row.invoice_value} symbol={false} dimZero />,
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
];

const RATE_COLUMNS: DataTableColumn<Gstr1RateWise>[] = [
  {
    id: "rate",
    header: "Rate",
    width: "7rem",
    cell: (row) => <span className="figure text-[12.5px] text-ink-soft">{row.key}%</span>,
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
  { id: "cess", header: "Cess", align: "right", cell: (row) => <Money value={row.cess} symbol={false} dimZero /> },
];

const HSN_COLUMNS: DataTableColumn<Gstr1Hsn>[] = [
  {
    id: "hsn",
    header: "HSN / SAC",
    width: "10rem",
    cell: (row) => <span className="figure text-[12.5px] text-ink-soft">{row.key}</span>,
  },
  { id: "quantity", header: "Quantity", align: "right", cell: (row) => <Quantity value={row.quantity} /> },
  {
    id: "taxable",
    header: "Taxable",
    align: "right",
    cell: (row) => <Money value={row.taxable_value} symbol={false} dimZero />,
  },
  { id: "cgst", header: "CGST", align: "right", cell: (row) => <Money value={row.cgst} symbol={false} dimZero /> },
  { id: "sgst", header: "SGST", align: "right", cell: (row) => <Money value={row.sgst} symbol={false} dimZero /> },
  { id: "igst", header: "IGST", align: "right", cell: (row) => <Money value={row.igst} symbol={false} dimZero /> },
  { id: "cess", header: "Cess", align: "right", cell: (row) => <Money value={row.cess} symbol={false} dimZero /> },
];

export default function Gstr1Page() {
  const [range, setRange] = useState({
    start: toISODate(startOfMonth(new Date())),
    end: todayISO(),
  });
  const params = { start: range.start || undefined, end: range.end || undefined };

  const query = useQuery({
    queryKey: qk.reports.gstr1(params),
    queryFn: () => reportsApi.gstr1(params),
  });

  return (
    <ReportFrame
      eyebrow="Reports"
      title="GSTR-1 outward supplies"
      description="The month's outward supplies in the shape the return expects — B2B invoices, notes, rate-wise and HSN."
      toolbar={<DateRangeBar value={range} onChange={setRange} />}
    >
      <QueryBoundary query={query} loadingLabel="Compiling GSTR-1…">
        {(data) => (
          <div className="flex flex-col gap-4">
            <RangeNote start={data.start} end={data.end} />

            <Card className="overflow-hidden">
              <CardHeader>
                <CardTitle>B2B invoices</CardTitle>
              </CardHeader>
              <DataTable
                columns={B2B_COLUMNS}
                rows={data.b2b}
                getRowId={(row) => `inv-${row.invoice_number}-${row.invoice_date}`}
                dense
                empty={<EmptyState title="No B2B invoices" description="There are no registered-party invoices in this period." />}
                footer={<B2bTotalsRow totals={data.b2b_totals} />}
              />
            </Card>

            <Card className="overflow-hidden">
              <CardHeader>
                <CardTitle>B2B credit notes</CardTitle>
              </CardHeader>
              <DataTable
                columns={B2B_COLUMNS}
                rows={data.b2b_credit_notes}
                getRowId={(row) => `cn-${row.invoice_number}-${row.invoice_date}`}
                dense
                empty={<EmptyState title="No B2B credit notes" description="There are no registered-party credit notes in this period." />}
                footer={<B2bTotalsRow totals={data.b2b_credit_note_totals} />}
              />
            </Card>

            <Card className="overflow-hidden">
              <CardHeader>
                <CardTitle>Rate-wise summary</CardTitle>
              </CardHeader>
              <DataTable
                columns={RATE_COLUMNS}
                rows={data.rate_wise}
                getRowId={(row) => row.key}
                dense
                empty={<EmptyState title="No rate-wise data" description="There are no rated supplies in this period." />}
              />
            </Card>

            <Card className="overflow-hidden">
              <CardHeader>
                <CardTitle>HSN summary</CardTitle>
              </CardHeader>
              <DataTable
                columns={HSN_COLUMNS}
                rows={data.hsn_summary}
                getRowId={(row) => row.key}
                dense
                empty={<EmptyState title="No HSN data" description="There are no goods or services classified in this period." />}
              />
            </Card>
          </div>
        )}
      </QueryBoundary>
    </ReportFrame>
  );
}
