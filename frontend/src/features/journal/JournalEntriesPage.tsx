import { useQuery } from "@tanstack/react-query";
import { BookOpenCheck, Plus } from "lucide-react";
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
import { journalApi } from "@/features/journal/api";
import type { JournalEntry } from "@/lib/api/models";
import { qk } from "@/lib/api/queryKeys";
import { formatDate } from "@/lib/dates";
import { useListView } from "@/hooks/useListView";
import { VOUCHER_TYPE_LABELS, VOUCHER_TYPE_OPTIONS } from "@/lib/options";

const STATUS_FILTER_OPTIONS = [
  { value: "", label: "All statuses" },
  { value: "DRAFT", label: "Draft" },
  { value: "POSTED", label: "Posted" },
];

export default function JournalEntriesPage() {
  const { canWrite } = useAuth();
  const navigate = useNavigate();
  const list = useListView({ initialPageSize: 50 });

  const entries = useQuery({
    queryKey: qk.journalEntries.list(list.params),
    queryFn: () => journalApi.list(list.params),
  });

  const columns: DataTableColumn<JournalEntry>[] = [
    {
      id: "entry_number",
      header: "Entry",
      width: "11rem",
      cell: (row) => (
        <div className="min-w-0">
          <div className="figure text-[13px] text-ink">{row.entry_number}</div>
          <div className="text-[12px] text-faint">{VOUCHER_TYPE_LABELS[row.voucher_type]}</div>
        </div>
      ),
    },
    {
      id: "entry_date",
      header: "Date",
      width: "9rem",
      cell: (row) => <span className="text-ink-soft">{formatDate(row.entry_date)}</span>,
    },
    {
      id: "narration",
      header: "Narration",
      cell: (row) => (
        <div className="min-w-0">
          <div className="truncate text-ink-soft">{row.narration || "—"}</div>
          {row.reference && <div className="truncate text-[12px] text-faint">{row.reference}</div>}
        </div>
      ),
    },
    {
      id: "debit",
      header: "Debit",
      align: "right",
      width: "10rem",
      cell: (row) => <Money value={row.total_debit} />,
    },
    {
      id: "credit",
      header: "Credit",
      align: "right",
      width: "10rem",
      cell: (row) => <Money value={row.total_credit} />,
    },
    {
      id: "status",
      header: "Status",
      width: "11rem",
      cell: (row) => (
        <div className="flex items-center gap-1.5">
          <StatusPill status={row.status} />
          {row.is_reversed && <Badge tone="danger">Reversed</Badge>}
        </div>
      ),
    },
  ];

  return (
    <div className="flex flex-col gap-6 animate-fade-up">
      <PageHeader
        eyebrow="Ledger"
        title="Journal entries"
        description="Every posting in these books — sales, purchases, receipts, payments and pure journals."
        actions={
          canWrite && (
            <Button variant="primary" leftIcon={<Plus />} onClick={() => navigate("/journal/new")}>
              New entry
            </Button>
          )
        }
        toolbar={
          <>
            <Input
              className="w-64"
              placeholder="Search by number, narration or reference…"
              value={list.search}
              onChange={(event) => list.setSearch(event.target.value)}
            />
            <Select
              className="w-44"
              value={list.filters.voucher_type ?? ""}
              onValueChange={(value) => list.setFilter("voucher_type", value)}
              options={[{ value: "", label: "All voucher types" }, ...VOUCHER_TYPE_OPTIONS]}
              emptyLabel="All voucher types"
            />
            <Select
              className="w-40"
              value={list.filters.status ?? ""}
              onValueChange={(value) => list.setFilter("status", value)}
              options={STATUS_FILTER_OPTIONS}
              emptyLabel="All statuses"
            />
          </>
        }
      />

      <Card className="overflow-hidden">
        <DataTable
          columns={columns}
          rows={entries.data?.results ?? []}
          getRowId={(row) => row.id}
          loading={entries.isLoading}
          onRowClick={(row) => navigate(`/journal/${row.id}`)}
          empty={
            <EmptyState
              icon={<BookOpenCheck />}
              title="No journal entries yet"
              description="Post a journal, record a receipt or raise an invoice — every movement lands here."
              action={
                canWrite && (
                  <Button variant="primary" leftIcon={<Plus />} onClick={() => navigate("/journal/new")}>
                    New entry
                  </Button>
                )
              }
            />
          }
        />
        {entries.data && entries.data.count > 0 && (
          <Pagination
            page={list.page}
            numPages={entries.data.num_pages}
            count={entries.data.count}
            pageSize={list.pageSize}
            onPageChange={list.setPage}
            onPageSizeChange={list.setPageSize}
          />
        )}
      </Card>
    </div>
  );
}
