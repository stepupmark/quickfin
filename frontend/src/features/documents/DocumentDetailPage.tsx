import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Ban, Check, Download, ExternalLink, Pencil, Plus, Trash2 } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { DetailList, type DetailItem } from "@/components/common/DetailList";
import { QueryBoundary } from "@/components/common/QueryBoundary";
import { StatusPill } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { ConfirmDialog } from "@/components/ui/Dialog";
import { Alert } from "@/components/ui/Feedback";
import { Money, Quantity } from "@/components/ui/MoneyText";
import { PageHeader } from "@/components/ui/PageHeader";
import { toast } from "@/components/ui/Toaster";
import { useAuth } from "@/features/auth/AuthProvider";
import { downloadDocument, openDocument } from "@/lib/api/client";
import { formatDate, formatDateTime } from "@/lib/dates";
import { errorMessage } from "@/lib/errors";
import { sumDecimals } from "@/lib/money";
import { SUPPLY_TYPE_LABELS, stateLabel } from "@/lib/options";

import { DOCUMENT_KINDS, DOCUMENT_QUERY_KEYS, type DocumentKind, type DocumentKindConfig, type DocumentView } from "./shared";

const TH = "whitespace-nowrap px-2.5 py-2 text-[10.5px] font-semibold uppercase tracking-[0.1em] text-muted";
const TD = "px-2.5 py-2 align-top text-ink-soft";

export function DocumentDetailPage({ kindKey }: { kindKey: DocumentKind }) {
  const config = DOCUMENT_KINDS[kindKey];
  const { id } = useParams<{ id: string }>();
  const keys = DOCUMENT_QUERY_KEYS[config.queryKeyRoot];

  const documentQuery = useQuery({
    queryKey: keys.detail(id ?? ""),
    queryFn: () => config.api.retrieve(id as string),
    enabled: Boolean(id),
  });

  return (
    <QueryBoundary query={documentQuery} loadingLabel="Opening document…">
      {(row) => <DocumentDetail config={config} row={row} />}
    </QueryBoundary>
  );
}

function DocumentDetail({ config, row }: { config: DocumentKindConfig; row: DocumentView }) {
  const { canWrite } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [confirm, setConfirm] = useState<null | "post" | "void" | "delete">(null);

  function invalidate() {
    void queryClient.invalidateQueries({ queryKey: [config.queryKeyRoot] });
  }

  const action = useMutation({
    mutationFn: (which: "post" | "void") =>
      which === "post" ? config.api.post(row.id, {}) : config.api.void(row.id, {}),
    onSuccess: (_result, which) => {
      invalidate();
      toast.success(which === "post" ? "Document posted" : "Document voided", row.number);
      setConfirm(null);
    },
    onError: (error) => toast.error("Action failed", errorMessage(error)),
  });

  const remove = useMutation({
    mutationFn: () => config.api.remove(row.id),
    onSuccess: () => {
      invalidate();
      toast.success("Draft deleted", row.number);
      navigate(config.basePath);
    },
    onError: (error) => toast.error("Could not delete draft", errorMessage(error)),
  });

  const partyName = row.customer_name ?? row.supplier_name ?? "—";
  const partyGstin = row.customer_gstin ?? row.supplier_gstin ?? "";
  const isDraft = row.status === "DRAFT";
  const isPosted = row.status === "POSTED";
  const isVoided = row.status === "VOID" || row.is_reversed;
  const raise = config.raise;

  async function downloadPdf() {
    try {
      await downloadDocument(config.api.pdfPath(row.id), `${row.number}.pdf`);
    } catch (error) {
      toast.error("Could not download PDF", errorMessage(error));
    }
  }

  async function openPdf() {
    try {
      await openDocument(config.api.pdfPath(row.id));
    } catch (error) {
      toast.error("Could not open PDF", errorMessage(error));
    }
  }

  const items: DetailItem[] = [
    { label: "Number", value: <span className="figure">{row.number}</span> },
    { label: "Date", value: formatDate(row.document_date) },
    { label: "Due date", value: row.due_date ? formatDate(row.due_date) : "—" },
    {
      label: config.partyLabel,
      value: (
        <>
          {partyName}
          {partyGstin && <span className="ml-2 figure text-[12px] text-faint">{partyGstin}</span>}
        </>
      ),
    },
    { label: "Place of supply", value: stateLabel(row.place_of_supply) },
    { label: "Supply type", value: SUPPLY_TYPE_LABELS[row.supply_type] },
    { label: "Reference", value: row.reference || "—" },
    { label: "Status", value: <StatusPill status={row.status} /> },
    {
      label: "Journal entry",
      value: row.journal_entry ? (
        <Link to={`/journal/${row.journal_entry}`} className="figure text-primary hover:underline">
          {row.journal_entry_number ?? row.journal_entry}
        </Link>
      ) : (
        "—"
      ),
    },
    { label: "Posted at", value: row.posted_at ? formatDateTime(row.posted_at) : "—" },
    { label: "Allocated", value: <Money value={row.allocated_amount} /> },
    { label: "Outstanding", value: <Money value={row.outstanding_amount} /> },
  ];

  return (
    <div className="flex flex-col gap-6 animate-fade-up">
      <PageHeader
        eyebrow={config.eyebrow}
        title={row.number}
        description={`${config.partyLabel}: ${partyName} • ${formatDate(row.document_date)}`}
        actions={
          <>
            <Button variant="outline" size="sm" leftIcon={<Download />} onClick={downloadPdf}>
              Download PDF
            </Button>
            <Button variant="outline" size="sm" leftIcon={<ExternalLink />} onClick={openPdf}>
              Open PDF
            </Button>
            {canWrite && isDraft && (
              <Button
                variant="outline"
                size="sm"
                leftIcon={<Pencil />}
                onClick={() => navigate(`${config.basePath}/${row.id}/edit`)}
              >
                Edit
              </Button>
            )}
            {canWrite && isDraft && (
              <Button variant="primary" size="sm" leftIcon={<Check />} onClick={() => setConfirm("post")}>
                Post
              </Button>
            )}
            {canWrite && isPosted && (
              <Button variant="secondary" size="sm" leftIcon={<Ban />} onClick={() => setConfirm("void")}>
                Void
              </Button>
            )}
            {canWrite && isDraft && (
              <Button variant="danger" size="sm" leftIcon={<Trash2 />} onClick={() => setConfirm("delete")}>
                Delete draft
              </Button>
            )}
            {canWrite && raise && !isVoided && (
              <Button variant="accent" size="sm" leftIcon={<Plus />} onClick={() => navigate(raise.createPath)}>
                {raise.actionLabel}
              </Button>
            )}
          </>
        }
      />

      {isVoided && (
        <Alert tone="warning" title="This document is void">
          Its journal entry has been reversed. The document stays in the register so the audit trail stays intact.
        </Alert>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Header</CardTitle>
        </CardHeader>
        <CardBody>
          <DetailList items={items} />
        </CardBody>
      </Card>

      <Card className="overflow-hidden">
        <CardHeader>
          <CardTitle>Lines</CardTitle>
        </CardHeader>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-[13px]">
            <thead>
              <tr className="border-b border-line-strong bg-surface-muted">
                <th className={`${TH} text-left`} style={{ width: "2.25rem" }}>
                  #
                </th>
                <th className={`${TH} text-left`}>Item</th>
                <th className={`${TH} text-right`} style={{ width: "8rem" }}>
                  Qty
                </th>
                <th className={`${TH} text-right`} style={{ width: "8rem" }}>
                  Rate
                </th>
                <th className={`${TH} text-right`} style={{ width: "7.5rem" }}>
                  Discount
                </th>
                <th className={`${TH} text-right`} style={{ width: "9rem" }}>
                  Taxable
                </th>
                <th className={`${TH} text-right`} style={{ width: "8rem" }}>
                  Tax
                </th>
                <th className={`${TH} text-right`} style={{ width: "9.5rem" }}>
                  Line total
                </th>
              </tr>
            </thead>

            <tbody>
              {row.lines.map((line) => {
                const accountCode = config.isSales ? line.revenue_account_code : line.expense_account_code;
                return (
                  <tr key={line.id} className="border-b border-line last:border-0">
                    <td className={`${TD} figure text-[12.5px] text-faint`}>{line.line_no}</td>
                    <td className={TD}>
                      <div className="min-w-0">
                        <div className="font-medium text-ink">{line.item_name}</div>
                        {line.description && <div className="text-[12px] text-muted">{line.description}</div>}
                        <div className="mt-0.5 flex flex-wrap items-center gap-3 text-[11px] text-faint">
                          {line.hsn_code && <span className="figure">HSN {line.hsn_code}</span>}
                          {accountCode && <span className="figure">A/c {accountCode}</span>}
                        </div>
                      </div>
                    </td>
                    <td className={`${TD} text-right`}>
                      <Quantity value={line.quantity} />
                      {line.uom && <span className="ml-1 text-[11px] text-faint">{line.uom}</span>}
                    </td>
                    <td className={`${TD} text-right`}>
                      <Money value={line.unit_price} />
                    </td>
                    <td className={`${TD} text-right`}>
                      <Money value={line.discount} dimZero />
                    </td>
                    <td className={`${TD} text-right`}>
                      <Money value={line.taxable_value} />
                    </td>
                    <td className={`${TD} text-right`}>
                      <Money value={sumDecimals([line.cgst, line.sgst, line.igst, line.cess])} dimZero />
                    </td>
                    <td className={`${TD} text-right font-medium text-ink`}>
                      <Money value={line.line_total} />
                    </td>
                  </tr>
                );
              })}
            </tbody>

            <tfoot className="border-t-2 border-line-strong bg-surface-muted">
              <TotalRow label="Taxable" value={<Money value={row.taxable_value} />} />
              <TotalRow label="CGST" value={<Money value={row.cgst_total} dimZero />} />
              <TotalRow label="SGST" value={<Money value={row.sgst_total} dimZero />} />
              <TotalRow label="IGST" value={<Money value={row.igst_total} dimZero />} />
              <TotalRow label="Cess" value={<Money value={row.cess_total} dimZero />} />
              <TotalRow label="Round off" value={<Money value={row.round_off} dimZero />} />
              <TotalRow label="Grand total" value={<Money value={row.grand_total} />} strong />
            </tfoot>
          </table>
        </div>

        {row.amount_in_words && (
          <div className="border-t border-line px-4 py-3 text-[12.5px] text-muted">
            <span className="font-medium text-ink-soft">In words: </span>
            {row.amount_in_words}
          </div>
        )}
      </Card>

      <ConfirmDialog
        open={confirm === "post"}
        onOpenChange={(open) => !open && setConfirm(null)}
        title="Post this document?"
        description="Posting writes the journal entry and the GST ledgers. It can no longer be edited afterwards — only voided."
        confirmLabel="Post"
        loading={action.isPending}
        onConfirm={() => action.mutate("post")}
      />

      <ConfirmDialog
        open={confirm === "void"}
        onOpenChange={(open) => !open && setConfirm(null)}
        title="Void this document?"
        description="The journal entry is reversed and the document is struck through in the register. This cannot be undone."
        confirmLabel="Void"
        tone="danger"
        loading={action.isPending}
        onConfirm={() => action.mutate("void")}
      />

      <ConfirmDialog
        open={confirm === "delete"}
        onOpenChange={(open) => !open && setConfirm(null)}
        title="Delete this draft?"
        description="A draft has no journal entry yet, so it is removed outright. This cannot be undone."
        confirmLabel="Delete draft"
        tone="danger"
        loading={remove.isPending}
        onConfirm={() => remove.mutate()}
      />
    </div>
  );
}

function TotalRow({ label, value, strong }: { label: string; value: ReactNode; strong?: boolean }) {
  return (
    <tr className="border-t border-line first:border-0">
      <td colSpan={7} className={`px-2.5 py-2 text-right text-[12.5px] ${strong ? "font-semibold text-ink" : "text-muted"}`}>
        {label}
      </td>
      <td className={`px-2.5 py-2 text-right ${strong ? "font-semibold text-ink" : "text-ink-soft"}`}>{value}</td>
    </tr>
  );
}
