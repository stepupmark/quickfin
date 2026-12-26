import { useQuery } from "@tanstack/react-query";
import { Plus, Wallet } from "lucide-react";
import { useNavigate } from "react-router-dom";

import { Badge, StatusPill } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { DataTable, type DataTableColumn } from "@/components/ui/DataTable";
import { EmptyState } from "@/components/ui/Feedback";
import { Input } from "@/components/ui/Input";
import { Money } from "@/components/ui/MoneyText";
import { PageHeader } from "@/components/ui/PageHeader";
import { Pagination } from "@/components/ui/Pagination";
import { Select } from "@/components/ui/Select";
import { useAuth } from "@/features/auth/AuthProvider";
import { paymentsApi } from "@/features/payments/api";
import { useListView } from "@/hooks/useListView";
import type { Payment } from "@/lib/api/models";
import { qk } from "@/lib/api/queryKeys";
import { formatDate } from "@/lib/dates";
import {
  DOCUMENT_STATUS_OPTIONS,
  PAYMENT_MODE_LABELS,
  PAYMENT_MODE_OPTIONS,
  PAYMENT_TYPE_LABELS,
  PAYMENT_TYPE_OPTIONS,
} from "@/lib/options";

export default function PaymentsPage() {
  const { canWrite } = useAuth();
  const navigate = useNavigate();
  const list = useListView({ initialPageSize: 50 });

  const payments = useQuery({
    queryKey: qk.payments.list(list.params),
    queryFn: () => paymentsApi.list(list.params),
  });

  const columns: DataTableColumn<Payment>[] = [
    {
      id: "number",
      header: "Number",
      width: "13rem",
      cell: (row) => (
        <div className="min-w-0">
          <div className="figure text-[13px] font-medium text-ink">{row.number}</div>
          <div className="truncate text-[12px] text-faint">{row.party_name}</div>
        </div>
      ),
    },
    {
      id: "type",
      header: "Type",
      width: "8rem",
      cell: (row) => (
        <Badge tone={row.payment_type === "RECEIPT" ? "info" : "warning"}>
          {PAYMENT_TYPE_LABELS[row.payment_type]}
        </Badge>
      ),
    },
    {
      id: "date",
      header: "Date",
      width: "9rem",
      cell: (row) => <span className="text-muted">{formatDate(row.payment_date)}</span>,
    },
    {
      id: "mode",
      header: "Mode",
      width: "7rem",
      hideBelow: "md",
      cell: (row) => <span className="text-muted">{PAYMENT_MODE_LABELS[row.mode]}</span>,
    },
    {
      id: "amount",
      header: "Amount",
      align: "right",
      width: "10rem",
      cell: (row) => <Money value={row.amount} className="font-semibold text-ink" />,
    },
    {
      id: "unallocated",
      header: "Unallocated",
      align: "right",
      width: "10rem",
      hideBelow: "md",
      cell: (row) => <Money value={row.unallocated_amount} dimZero className="text-muted" />,
    },
    {
      id: "status",
      header: "Status",
      width: "9rem",
      cell: (row) => <StatusPill status={row.status} />,
    },
  ];

  return (
    <div className="flex flex-col gap-6 animate-fade-up">
      <PageHeader
        eyebrow="Money"
        title="Payments & receipts"
        description="Money in from customers against invoices; money out to suppliers against bills."
        actions={
          canWrite && (
            <Button variant="primary" leftIcon={<Plus />} onClick={() => navigate("/payments/new")}>
              Record payment
            </Button>
          )
        }
        toolbar={
          <>
            <Input
              className="w-72"
              placeholder="Search by number, party or reference…"
              value={list.search}
              onChange={(event) => list.setSearch(event.target.value)}
            />
            <Select
              className="w-44"
              value={list.filters.payment_type ?? ""}
              onValueChange={(value) => list.setFilter("payment_type", value)}
              options={[{ value: "", label: "All types" }, ...PAYMENT_TYPE_OPTIONS]}
              emptyLabel="All types"
            />
            <Select
              className="w-40"
              value={list.filters.mode ?? ""}
              onValueChange={(value) => list.setFilter("mode", value)}
              options={[{ value: "", label: "All modes" }, ...PAYMENT_MODE_OPTIONS]}
              emptyLabel="All modes"
            />
            <Select
              className="w-40"
              value={list.filters.status ?? ""}
              onValueChange={(value) => list.setFilter("status", value)}
              options={[{ value: "", label: "All statuses" }, ...DOCUMENT_STATUS_OPTIONS]}
              emptyLabel="All statuses"
            />
          </>
        }
      />

      <Card className="overflow-hidden">
        <DataTable
          columns={columns}
          rows={payments.data?.results ?? []}
          getRowId={(row) => row.id}
          loading={payments.isLoading}
          onRowClick={(row) => navigate(`/payments/${row.id}`)}
          empty={
            <EmptyState
              icon={<Wallet />}
              title="No payments yet"
              description="Record a receipt from a customer or a payment to a supplier to start."
              action={
                canWrite && (
                  <Button variant="primary" leftIcon={<Plus />} onClick={() => navigate("/payments/new")}>
                    Record payment
                  </Button>
                )
              }
            />
          }
        />
        {payments.data && payments.data.count > 0 && (
          <Pagination
            page={list.page}
            numPages={payments.data.num_pages}
            count={payments.data.count}
            pageSize={list.pageSize}
            onPageChange={list.setPage}
            onPageSizeChange={list.setPageSize}
          />
        )}
      </Card>
    </div>
  );
}
