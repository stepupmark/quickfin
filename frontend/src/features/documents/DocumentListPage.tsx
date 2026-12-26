import { useQuery } from "@tanstack/react-query";
import { FileText, Plus } from "lucide-react";
import { useNavigate } from "react-router-dom";

import { StatusPill } from "@/components/ui/Badge";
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
import { useListView } from "@/hooks/useListView";
import { formatDate } from "@/lib/dates";
import { DOCUMENT_STATUS_OPTIONS, stateLabel } from "@/lib/options";

import { DOCUMENT_KINDS, DOCUMENT_QUERY_KEYS, type DocumentKind, type DocumentView } from "./shared";

export function DocumentListPage({ kindKey }: { kindKey: DocumentKind }) {
  const config = DOCUMENT_KINDS[kindKey];
  const keys = DOCUMENT_QUERY_KEYS[config.queryKeyRoot];
  const { canWrite } = useAuth();
  const navigate = useNavigate();
  const list = useListView();

  const documents = useQuery({
    queryKey: keys.list(list.params),
    queryFn: () => config.api.list(list.params),
  });

  const columns: DataTableColumn<DocumentView>[] = [
    {
      id: "number",
      header: config.numberLabel,
      cell: (row) => (
        <div className="min-w-0">
          <div className="figure text-[12.5px] font-medium text-ink">{row.number}</div>
          <div className="text-[12px] text-muted">{row.customer_name ?? row.supplier_name ?? "—"}</div>
        </div>
      ),
    },
    {
      id: "date",
      header: "Date",
      width: "8rem",
      cell: (row) => <span className="whitespace-nowrap">{formatDate(row.document_date)}</span>,
    },
    {
      id: "due_date",
      header: "Due date",
      width: "8rem",
      hideBelow: "md",
      cell: (row) => <span className="whitespace-nowrap">{row.due_date ? formatDate(row.due_date) : "—"}</span>,
    },
    {
      id: "place_of_supply",
      header: "Place of supply",
      width: "10rem",
      hideBelow: "lg",
      cell: (row) => <span className="truncate">{stateLabel(row.place_of_supply)}</span>,
    },
    {
      id: "taxable_value",
      header: "Taxable",
      align: "right",
      width: "9rem",
      hideBelow: "md",
      cell: (row) => <Money value={row.taxable_value} />,
    },
    {
      id: "tax_total",
      header: "Tax",
      align: "right",
      width: "8rem",
      hideBelow: "lg",
      cell: (row) => <Money value={row.tax_total} dimZero />,
    },
    {
      id: "grand_total",
      header: "Grand total",
      align: "right",
      width: "9.5rem",
      cell: (row) => <Money value={row.grand_total} className="font-semibold text-ink" />,
    },
    {
      id: "outstanding_amount",
      header: "Outstanding",
      align: "right",
      width: "9.5rem",
      hideBelow: "md",
      cell: (row) => <Money value={row.outstanding_amount} dimZero />,
    },
    {
      id: "status",
      header: "Status",
      width: "9rem",
      cell: (row) => <StatusPill status={row.status} />,
    },
  ];

  const newButton = (
    <Button variant="primary" leftIcon={<Plus />} onClick={() => navigate(`${config.basePath}/new`)}>
      New {config.singular}
    </Button>
  );

  return (
    <div className="flex flex-col gap-6 animate-fade-up">
      <PageHeader
        eyebrow={config.eyebrow}
        title={config.title}
        description={config.description}
        actions={canWrite && newButton}
        toolbar={
          <>
            <Input
              className="w-64"
              placeholder={`Search ${config.title.toLowerCase()}…`}
              value={list.search}
              onChange={(event) => list.setSearch(event.target.value)}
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
          rows={documents.data?.results ?? []}
          getRowId={(row) => row.id}
          loading={documents.isLoading}
          onRowClick={(row) => navigate(`${config.basePath}/${row.id}`)}
          empty={
            <EmptyState
              icon={<FileText />}
              title={`No ${config.title.toLowerCase()} yet`}
              description={config.description}
              action={canWrite && newButton}
            />
          }
        />
        {documents.data && documents.data.count > 0 && (
          <Pagination
            page={list.page}
            numPages={documents.data.num_pages}
            count={documents.data.count}
            pageSize={list.pageSize}
            onPageChange={list.setPage}
            onPageSizeChange={list.setPageSize}
          />
        )}
      </Card>
    </div>
  );
}
