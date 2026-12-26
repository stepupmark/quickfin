import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Ban, CheckCircle2, Download, FileText, Pencil, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { DetailList } from "@/components/common/DetailList";
import { QueryBoundary } from "@/components/common/QueryBoundary";
import { Badge, StatusPill } from "@/components/ui/Badge";
import { Button, IconButton } from "@/components/ui/Button";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { DataTable, type DataTableColumn } from "@/components/ui/DataTable";
import { ConfirmDialog } from "@/components/ui/Dialog";
import { Alert } from "@/components/ui/Feedback";
import { Field } from "@/components/ui/Field";
import { Input } from "@/components/ui/Input";
import { Money } from "@/components/ui/MoneyText";
import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import { toast } from "@/components/ui/Toaster";
import { useAuth } from "@/features/auth/AuthProvider";
import { paymentsApi, type AllocationPayload } from "@/features/payments/api";
import { purchaseBillsApi } from "@/features/purchases/api";
import { salesInvoicesApi } from "@/features/sales/api";
import { downloadDocument, openDocument } from "@/lib/api/client";
import type { Allocation, Payment } from "@/lib/api/models";
import { qk } from "@/lib/api/queryKeys";
import { formatDate, formatDateTime } from "@/lib/dates";
import { errorMessage } from "@/lib/errors";
import { Decimal, formatMoney, toDecimal } from "@/lib/money";
import { PAYMENT_MODE_LABELS, PAYMENT_TYPE_LABELS } from "@/lib/options";

export default function PaymentDetailPage() {
  const { id = "" } = useParams();

  const detail = useQuery({
    queryKey: qk.payments.detail(id),
    queryFn: () => paymentsApi.retrieve(id),
  });

  return (
    <QueryBoundary query={detail} loadingLabel="Opening payment…">
      {(payment) => <PaymentDetail payment={payment} />}
    </QueryBoundary>
  );
}

function PaymentDetail({ payment }: { payment: Payment }) {
  const { canWrite } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [confirmPost, setConfirmPost] = useState(false);
  const [confirmVoid, setConfirmVoid] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const isDraft = payment.status === "DRAFT";
  const isPosted = payment.status === "POSTED";
  const isReceipt = payment.payment_type === "RECEIPT";

  function invalidate() {
    void queryClient.invalidateQueries({ queryKey: ["payments"] });
  }

  const postPayment = useMutation({
    mutationFn: () => paymentsApi.post(payment.id, {}),
    onSuccess: () => {
      invalidate();
      toast.success("Payment posted");
      setConfirmPost(false);
    },
    onError: (error) => toast.error("Could not post payment", errorMessage(error)),
  });

  const voidPayment = useMutation({
    mutationFn: () => paymentsApi.void(payment.id, {}),
    onSuccess: () => {
      invalidate();
      toast.success("Payment voided");
      setConfirmVoid(false);
    },
    onError: (error) => toast.error("Could not void payment", errorMessage(error)),
  });

  const removePayment = useMutation({
    mutationFn: () => paymentsApi.remove(payment.id),
    onSuccess: () => {
      invalidate();
      toast.success("Draft deleted");
      navigate("/payments");
    },
    onError: (error) => toast.error("Could not delete draft", errorMessage(error)),
  });

  const allocated = toDecimal(payment.amount).minus(toDecimal(payment.unallocated_amount));

  return (
    <div className="flex flex-col gap-6 animate-fade-up">
      <PageHeader
        eyebrow={isReceipt ? "Receipt" : "Payment"}
        title={payment.number}
        description={`${payment.party_name} · ${formatDate(payment.payment_date)}`}
        actions={
          <>
            <Button
              variant="outline"
              leftIcon={<FileText />}
              onClick={() => void openDocument(paymentsApi.pdfPath(payment.id))}
            >
              Open PDF
            </Button>
            <Button
              variant="outline"
              leftIcon={<Download />}
              onClick={() => void downloadDocument(paymentsApi.pdfPath(payment.id), `${payment.number}.pdf`)}
            >
              Download PDF
            </Button>
            {canWrite && isDraft && (
              <Button variant="primary" leftIcon={<CheckCircle2 />} onClick={() => setConfirmPost(true)}>
                Post
              </Button>
            )}
            {canWrite && isPosted && (
              <Button variant="danger" leftIcon={<Ban />} onClick={() => setConfirmVoid(true)}>
                Void
              </Button>
            )}
            {canWrite && isDraft && (
              <Button variant="secondary" leftIcon={<Pencil />} onClick={() => navigate(`/payments/${payment.id}/edit`)}>
                Edit
              </Button>
            )}
            {canWrite && isDraft && (
              <Button variant="ghost" leftIcon={<Trash2 />} onClick={() => setConfirmDelete(true)}>
                Delete draft
              </Button>
            )}
          </>
        }
      />

      <Card>
        <CardBody>
          <DetailList
            items={[
              { label: "Number", value: <span className="figure text-ink">{payment.number}</span> },
              {
                label: "Type",
                value: <Badge tone={isReceipt ? "info" : "warning"}>{PAYMENT_TYPE_LABELS[payment.payment_type]}</Badge>,
              },
              { label: "Date", value: formatDate(payment.payment_date) },
              {
                label: "Party",
                value: (
                  <>
                    {payment.party_name}
                    <span className="ml-2 text-faint">{isReceipt ? "Customer" : "Supplier"}</span>
                  </>
                ),
              },
              { label: "Mode", value: PAYMENT_MODE_LABELS[payment.mode] },
              { label: "Instrument no.", value: payment.instrument_no || "—" },
              { label: "Reference", value: payment.reference || "—" },
              { label: "Bank account", value: payment.bank_account_code || "—" },
              { label: "Amount", value: <Money value={payment.amount} className="font-semibold text-ink" /> },
              { label: "Allocated", value: <Money value={allocated} /> },
              { label: "Unallocated", value: <Money value={payment.unallocated_amount} dimZero /> },
              { label: "Status", value: <StatusPill status={payment.status} /> },
              {
                label: "Journal entry",
                value: payment.journal_entry ? (
                  <Link className="text-primary hover:underline" to={`/journal/${payment.journal_entry}`}>
                    {payment.journal_entry_number ?? "View entry"}
                  </Link>
                ) : (
                  "—"
                ),
              },
              { label: "Posted at", value: formatDateTime(payment.posted_at) },
              { label: "Narration", value: payment.narration || "—", wide: true },
            ]}
          />
        </CardBody>
      </Card>

      {isDraft && (
        <Alert tone="info" title="Not posted yet">
          Allocations become available once the payment is posted.
        </Alert>
      )}

      {isPosted && <AllocationsCard payment={payment} />}

      <ConfirmDialog
        open={confirmPost}
        onOpenChange={setConfirmPost}
        title="Post this payment?"
        description="Posting writes it to the ledger and makes it available for allocation. It cannot be edited afterwards — only reversed."
        confirmLabel="Post payment"
        loading={postPayment.isPending}
        onConfirm={() => postPayment.mutate()}
      />
      <ConfirmDialog
        open={confirmVoid}
        onOpenChange={setConfirmVoid}
        title="Void this payment?"
        description="A reversing entry is posted and the payment is marked void. Remove any allocations first."
        confirmLabel="Void payment"
        tone="danger"
        loading={voidPayment.isPending}
        onConfirm={() => voidPayment.mutate()}
      />
      <ConfirmDialog
        open={confirmDelete}
        onOpenChange={setConfirmDelete}
        title="Delete this draft?"
        description="The draft is removed permanently. Nothing has been posted to the ledger."
        confirmLabel="Delete draft"
        tone="danger"
        loading={removePayment.isPending}
        onConfirm={() => removePayment.mutate()}
      />
    </div>
  );
}

interface OpenDoc {
  id: string;
  number: string;
  document_date: string;
  outstanding_amount: string;
  party_name: string;
}

function AllocationsCard({ payment }: { payment: Payment }) {
  const { canWrite } = useAuth();
  const queryClient = useQueryClient();
  const [selectedDoc, setSelectedDoc] = useState("");
  const [amount, setAmount] = useState("");

  const isReceipt = payment.payment_type === "RECEIPT";
  const canAllocate = canWrite && payment.status !== "DRAFT" && payment.status !== "VOID";
  const unallocated = toDecimal(payment.unallocated_amount);
  const nothingLeft = unallocated.lte(0);

  const openDocs = useQuery({
    queryKey: ["payments", payment.id, "open-documents"],
    queryFn: async (): Promise<OpenDoc[]> => {
      if (isReceipt) {
        const page = await salesInvoicesApi.list({ status: "POSTED", page_size: 100 });
        return page.results
          .filter((doc) => toDecimal(doc.outstanding_amount).gt(0))
          .map((doc) => ({
            id: doc.id,
            number: doc.number,
            document_date: doc.document_date,
            outstanding_amount: doc.outstanding_amount,
            party_name: doc.customer_name,
          }));
      }
      const page = await purchaseBillsApi.list({ status: "POSTED", page_size: 100 });
      return page.results
        .filter((doc) => toDecimal(doc.outstanding_amount).gt(0))
        .map((doc) => ({
          id: doc.id,
          number: doc.number,
          document_date: doc.document_date,
          outstanding_amount: doc.outstanding_amount,
          party_name: doc.supplier_name,
        }));
    },
    enabled: canAllocate,
  });

  function invalidate() {
    void queryClient.invalidateQueries({ queryKey: ["payments"] });
  }

  const allocate = useMutation({
    mutationFn: (payload: AllocationPayload) => paymentsApi.allocations.create(payment.id, payload),
    onSuccess: () => {
      invalidate();
      toast.success("Allocation added");
      setSelectedDoc("");
      setAmount("");
    },
    onError: (error) => toast.error("Could not allocate", errorMessage(error)),
  });

  const removeAllocation = useMutation({
    mutationFn: (allocationId: string) => paymentsApi.allocations.remove(payment.id, allocationId),
    onSuccess: () => {
      invalidate();
      toast.success("Allocation removed");
    },
    onError: (error) => toast.error("Could not remove allocation", errorMessage(error)),
  });

  const docOptions = (openDocs.data ?? []).map((doc) => ({
    value: doc.id,
    label: `${doc.number} — ${doc.party_name} — outstanding ${formatMoney(doc.outstanding_amount)}`,
  }));

  const amountDecimal = toDecimal(amount);
  const canSubmit =
    canAllocate &&
    !nothingLeft &&
    selectedDoc !== "" &&
    amount.trim() !== "" &&
    amountDecimal.gt(0) &&
    amountDecimal.lte(unallocated);

  function onSelectDoc(docId: string) {
    setSelectedDoc(docId);
    const doc = (openDocs.data ?? []).find((candidate) => candidate.id === docId);
    if (!doc) {
      setAmount("");
      return;
    }
    const suggested = Decimal.min(unallocated, toDecimal(doc.outstanding_amount));
    setAmount(suggested.toFixed(2));
  }

  function submit() {
    if (!canSubmit) return;
    allocate.mutate({
      amount: amount.trim(),
      ...(isReceipt ? { invoice: selectedDoc } : { bill: selectedDoc }),
    });
  }

  const columns: DataTableColumn<Allocation>[] = [
    {
      id: "document",
      header: "Document",
      cell: (allocation) => (
        <Link
          className="figure text-primary hover:underline"
          to={
            allocation.document_kind === "SALES_INVOICE"
              ? `/sales/invoices/${allocation.document_id}`
              : `/purchases/bills/${allocation.document_id}`
          }
        >
          {allocation.document_number}
        </Link>
      ),
    },
    {
      id: "date",
      header: "Document date",
      width: "10rem",
      cell: (allocation) => <span className="text-muted">{formatDate(allocation.document_date)}</span>,
    },
    {
      id: "amount",
      header: "Amount",
      align: "right",
      width: "10rem",
      cell: (allocation) => <Money value={allocation.amount} />,
    },
    {
      id: "actions",
      header: "",
      align: "right",
      width: "3.5rem",
      cell: (allocation) =>
        canWrite ? (
          <IconButton
            label="Remove allocation"
            size="sm"
            variant="ghost"
            disabled={removeAllocation.isPending}
            onClick={() => removeAllocation.mutate(allocation.id)}
          >
            <Trash2 />
          </IconButton>
        ) : null,
    },
  ];

  return (
    <Card>
      <CardHeader>
        <CardTitle>Allocations</CardTitle>
        <span className="text-[12.5px] text-faint">Applied against posted documents</span>
      </CardHeader>

      <DataTable
        columns={columns}
        rows={payment.allocations}
        getRowId={(allocation) => allocation.id}
        empty={<div className="px-3 py-8 text-center text-[13px] text-faint">Nothing allocated yet.</div>}
      />

      <CardBody className="flex flex-col gap-4 border-t border-line">
        <div className="flex items-center gap-2 rounded-md border border-line bg-surface-muted px-4 py-3">
          <span className="text-[11px] font-semibold uppercase tracking-[0.12em] text-faint">Unallocated:</span>
          <Money value={payment.unallocated_amount} className="text-[18px] font-semibold text-ink" dimZero />
        </div>

        {canAllocate && (
          <div className="flex flex-wrap items-end gap-3">
            <Field label="Open document" className="min-w-[18rem] flex-1">
              <Select
                value={selectedDoc}
                onValueChange={onSelectDoc}
                options={docOptions}
                placeholder={openDocs.isLoading ? "Loading documents…" : "Select a document"}
                emptyLabel="Select a document"
                disabled={nothingLeft}
              />
            </Field>
            <Field label="Amount" className="w-40">
              <Input
                className="figure"
                inputMode="decimal"
                placeholder="0.00"
                value={amount}
                disabled={nothingLeft}
                onChange={(event) => setAmount(event.target.value)}
              />
            </Field>
            <Button variant="primary" disabled={!canSubmit} loading={allocate.isPending} onClick={submit}>
              Allocate
            </Button>
          </div>
        )}

        {canAllocate && nothingLeft && (
          <p className="text-[12.5px] text-muted">This payment is fully allocated.</p>
        )}
        {allocate.isError && <p className="text-[12px] text-danger">{errorMessage(allocate.error)}</p>}
      </CardBody>
    </Card>
  );
}
