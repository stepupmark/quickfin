import { useQuery } from "@tanstack/react-query";
import { startOfMonth } from "date-fns";
import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";

import { QueryBoundary } from "@/components/common/QueryBoundary";
import { ReportFrame } from "@/components/common/ReportFrame";
import { DateRangeBar, RangeNote } from "@/components/common/ReportFilters";
import { AccountSelect } from "@/components/common/selects";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { DataTable, type DataTableColumn } from "@/components/ui/DataTable";
import { EmptyState } from "@/components/ui/Feedback";
import { Field } from "@/components/ui/Field";
import { Money } from "@/components/ui/MoneyText";
import { reportsApi } from "@/features/reports/api";
import type { GeneralLedgerRow } from "@/lib/api/models";
import { qk } from "@/lib/api/queryKeys";
import { formatDate, toISODate, todayISO } from "@/lib/dates";

function Summary({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      <span className="text-[11px] font-semibold uppercase tracking-[0.12em] text-faint">{label}</span>
      <span className="text-[15px]">{value}</span>
    </div>
  );
}

export default function GeneralLedgerPage() {
  const [accountId, setAccountId] = useState("");
  const [range, setRange] = useState({
    start: toISODate(startOfMonth(new Date())),
    end: todayISO(),
  });

  const params = {
    account_id: accountId,
    date_from: range.start || undefined,
    date_to: range.end || undefined,
  };

  const query = useQuery({
    queryKey: qk.reports.generalLedger(params),
    queryFn: () => reportsApi.generalLedger(params),
    enabled: !!accountId,
  });

  const columns: DataTableColumn<GeneralLedgerRow>[] = [
    {
      id: "date",
      header: "Date",
      width: "8.5rem",
      cell: (row) => <span className="text-muted">{formatDate(row.entry_date)}</span>,
    },
    {
      id: "entry",
      header: "Entry",
      width: "8rem",
      cell: (row) => (
        <Link to={`/journal/${row.entry_id}`} className="figure text-[12.5px] text-primary hover:underline">
          {row.entry_number}
        </Link>
      ),
    },
    {
      id: "narration",
      header: "Narration",
      cell: (row) => <span className="text-muted">{row.narration || row.description || "—"}</span>,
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
      title="General ledger"
      description="Every posting to one account, with a running balance carried from the opening figure."
      toolbar={
        <DateRangeBar value={range} onChange={setRange} endLabel="As on">
          <Field label="Account" className="w-[20rem]">
            <AccountSelect value={accountId} onChange={setAccountId} />
          </Field>
        </DateRangeBar>
      }
    >
      {!accountId ? (
        <Card>
          <EmptyState
            title="Choose an account"
            description="Pick a ledger from the filter above to see its postings and running balance."
          />
        </Card>
      ) : (
        <QueryBoundary query={query} loadingLabel="Building the ledger…">
          {(data) => (
            <div className="flex flex-col gap-4">
              <Card>
                <CardHeader>
                  <CardTitle>
                    <span className="figure mr-2 text-muted">{data.account.code}</span>
                    {data.account.name}
                  </CardTitle>
                  <RangeNote start={data.date_from} end={data.date_to} />
                </CardHeader>
                <CardBody className="grid grid-cols-2 gap-5 sm:grid-cols-4">
                  <Summary label="Opening balance" value={<Money value={data.opening_balance} tone="muted" />} />
                  <Summary label="Total debit" value={<Money value={data.total_debit} tone="debit" />} />
                  <Summary label="Total credit" value={<Money value={data.total_credit} tone="credit" />} />
                  <Summary
                    label="Closing balance"
                    value={<Money value={data.closing_balance} className="font-semibold" />}
                  />
                </CardBody>
              </Card>

              <Card className="overflow-hidden">
                <DataTable
                  columns={columns}
                  rows={data.rows}
                  getRowId={(row) => row.entry_id}
                  empty={
                    <EmptyState
                      title="No postings"
                      description="There are no entries for this account in the chosen period."
                    />
                  }
                />
              </Card>
            </div>
          )}
        </QueryBoundary>
      )}
    </ReportFrame>
  );
}
