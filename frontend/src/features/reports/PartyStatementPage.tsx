import { useQuery } from "@tanstack/react-query";
import { startOfMonth } from "date-fns";
import { FileText } from "lucide-react";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { QueryBoundary } from "@/components/common/QueryBoundary";
import { ReportFrame } from "@/components/common/ReportFrame";
import { DateRangeBar, RangeNote } from "@/components/common/ReportFilters";
import { CustomerSelect, SupplierSelect } from "@/components/common/selects";
import { Badge, type BadgeTone } from "@/components/ui/Badge";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { DataTable, type DataTableColumn } from "@/components/ui/DataTable";
import { EmptyState } from "@/components/ui/Feedback";
import { Field } from "@/components/ui/Field";
import { Money } from "@/components/ui/MoneyText";
import { SegmentedControl, type SegmentedOption } from "@/components/ui/Tabs";
import { reportsApi } from "@/features/reports/api";
import type { StatementRow, StatementPartyType } from "@/lib/api/models";
import { qk } from "@/lib/api/queryKeys";
import { formatDate, toISODate, todayISO } from "@/lib/dates";

const PARTY_TYPE_OPTIONS: SegmentedOption<StatementPartyType>[] = [
  { value: "CUSTOMER", label: "Customer" },
  { value: "SUPPLIER", label: "Supplier" },
];

const STATEMENT_KIND: Record<StatementRow["kind"], { label: string; route: string; tone: BadgeTone }> = {
  INVOICE: { label: "Invoice", route: "/sales/invoices", tone: "info" },
  CREDIT_NOTE: { label: "Credit note", route: "/sales/credit-notes", tone: "warning" },
  BILL: { label: "Bill", route: "/purchases/bills", tone: "neutral" },
  DEBIT_NOTE: { label: "Debit note", route: "/purchases/debit-notes", tone: "warning" },
  RECEIPT: { label: "Receipt", route: "/payments", tone: "success" },
  PAYMENT: { label: "Payment", route: "/payments", tone: "success" },
};

export default function PartyStatementPage() {
  const [searchParams] = useSearchParams();
  const typeParam = searchParams.get("party_type");

  const [partyType, setPartyType] = useState<StatementPartyType>(
    typeParam === "SUPPLIER" ? "SUPPLIER" : "CUSTOMER",
  );
  const [partyId, setPartyId] = useState(searchParams.get("party_id") ?? "");
  const [range, setRange] = useState({
    start: toISODate(startOfMonth(new Date())),
    end: todayISO(),
  });

  const params = {
    party_type: partyType,
    party_id: partyId,
    date_from: range.start || undefined,
    date_to: range.end || undefined,
  };

  const query = useQuery({
    queryKey: qk.reports.partyStatement(params),
    queryFn: () => reportsApi.partyStatement(params),
    enabled: !!partyId,
  });

  const columns: DataTableColumn<StatementRow>[] = [
    {
      id: "date",
      header: "Date",
      width: "8.5rem",
      cell: (row) => <span className="text-muted">{formatDate(row.date)}</span>,
    },
    {
      id: "kind",
      header: "Kind",
      width: "8rem",
      cell: (row) => <Badge tone={STATEMENT_KIND[row.kind].tone}>{STATEMENT_KIND[row.kind].label}</Badge>,
    },
    {
      id: "number",
      header: "Number",
      width: "9rem",
      cell: (row) => (
        <Link
          to={`${STATEMENT_KIND[row.kind].route}/${row.document_id}`}
          className="figure text-[12.5px] text-primary hover:underline"
        >
          {row.number}
        </Link>
      ),
    },
    {
      id: "due_date",
      header: "Due date",
      width: "8.5rem",
      hideBelow: "md",
      cell: (row) => <span className="text-muted">{formatDate(row.due_date)}</span>,
    },
    {
      id: "debit",
      header: "Debit",
      align: "right",
      cell: (row) => <Money value={row.debit} symbol={false} tone="debit" dimZero />,
    },
    {
      id: "credit",
      header: "Credit",
      align: "right",
      cell: (row) => <Money value={row.credit} symbol={false} tone="credit" dimZero />,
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
      title="Party statement"
      description="A running account of one customer or supplier — invoices, notes and payments in date order."
      toolbar={
        <DateRangeBar value={range} onChange={setRange} endLabel="As on">
          <Field label="Party type" className="w-[9.5rem]">
            <SegmentedControl
              value={partyType}
              onChange={(value) => {
                setPartyType(value);
                setPartyId("");
              }}
              options={PARTY_TYPE_OPTIONS}
            />
          </Field>
          <Field label={partyType === "CUSTOMER" ? "Customer" : "Supplier"} className="w-[16rem]">
            {partyType === "CUSTOMER" ? (
              <CustomerSelect value={partyId} onChange={setPartyId} />
            ) : (
              <SupplierSelect value={partyId} onChange={setPartyId} />
            )}
          </Field>
        </DateRangeBar>
      }
    >
      {!partyId ? (
        <Card>
          <EmptyState
            icon={<FileText />}
            title="Choose a party"
            description="Pick a customer or supplier from the filter above to see their statement."
          />
        </Card>
      ) : (
        <QueryBoundary query={query} loadingLabel="Building the statement…">
          {(data) => (
            <div className="flex flex-col gap-4">
              <Card className="overflow-hidden">
                <CardHeader>
                  <CardTitle>{data.party_name}</CardTitle>
                  <div className="flex items-center gap-3">
                    <Badge tone="neutral">{data.party_type === "CUSTOMER" ? "Customer" : "Supplier"}</Badge>
                    <RangeNote start={data.date_from} end={data.date_to} />
                  </div>
                </CardHeader>

                <div className="flex items-center justify-between border-b border-line bg-surface-muted/50 px-3 py-2 text-[13px]">
                  <span className="font-medium text-ink-soft">Opening balance</span>
                  <Money value={data.opening_balance} symbol={false} tone="muted" />
                </div>

                <DataTable
                  columns={columns}
                  rows={data.rows}
                  getRowId={(row) => `${row.kind}-${row.document_id}`}
                  empty={
                    <EmptyState
                      title="No activity"
                      description="There are no documents for this party in the selected period."
                    />
                  }
                  footer={
                    <tr>
                      <td
                        colSpan={4}
                        className="px-3 py-2.5 text-[11px] font-semibold uppercase tracking-[0.1em] text-muted"
                      >
                        Totals
                      </td>
                      <td className="px-3 py-2.5 text-right">
                        <Money value={data.total_debit} symbol={false} tone="debit" />
                      </td>
                      <td className="px-3 py-2.5 text-right">
                        <Money value={data.total_credit} symbol={false} tone="credit" />
                      </td>
                      <td className="px-3 py-2.5" />
                    </tr>
                  }
                />
              </Card>

              <Card>
                <CardBody className="flex flex-wrap items-center justify-between gap-4">
                  <span className="text-[11px] font-semibold uppercase tracking-[0.14em] text-faint">
                    Closing balance
                  </span>
                  <Money value={data.closing_balance} className="text-[20px] font-semibold" />
                </CardBody>
              </Card>
            </div>
          )}
        </QueryBoundary>
      )}
    </ReportFrame>
  );
}
