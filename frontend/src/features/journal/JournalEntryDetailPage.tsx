import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, CheckCircle2, RotateCcw } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { DetailList, type DetailItem } from "@/components/common/DetailList";
import { QueryBoundary } from "@/components/common/QueryBoundary";
import { StatusPill } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { ConfirmDialog, Dialog, DialogBody, DialogContent, DialogFooter, DialogHeader } from "@/components/ui/Dialog";
import { Alert } from "@/components/ui/Feedback";
import { Field } from "@/components/ui/Field";
import { Input, Textarea } from "@/components/ui/Input";
import { Money } from "@/components/ui/MoneyText";
import { PageHeader } from "@/components/ui/PageHeader";
import { toast } from "@/components/ui/Toaster";
import { useAuth } from "@/features/auth/AuthProvider";
import { journalApi, type ReverseEntryPayload } from "@/features/journal/api";
import { qk } from "@/lib/api/queryKeys";
import { formatDate, formatDateTime, todayISO } from "@/lib/dates";
import { errorMessage } from "@/lib/errors";
import { VOUCHER_TYPE_LABELS } from "@/lib/options";

export default function JournalEntryDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { canWrite } = useAuth();

  const [confirmPost, setConfirmPost] = useState(false);
  const [reverseOpen, setReverseOpen] = useState(false);

  const entry = useQuery({
    queryKey: qk.journalEntries.detail(id!),
    queryFn: () => journalApi.retrieve(id!),
    enabled: !!id,
  });

  const postEntry = useMutation({
    mutationFn: () => journalApi.postEntry(id!),
    onSuccess: (updated) => {
      void queryClient.invalidateQueries({ queryKey: ["journal-entries"] });
      toast.success("Entry posted", updated.entry_number);
      setConfirmPost(false);
    },
    onError: (error) => toast.error("Could not post entry", errorMessage(error)),
  });

  const reverse = useMutation({
    mutationFn: (payload: ReverseEntryPayload) => journalApi.reverse(id!, payload),
    onSuccess: (reversal) => {
      void queryClient.invalidateQueries({ queryKey: ["journal-entries"] });
      toast.success("Entry reversed", reversal.entry_number);
      setReverseOpen(false);
      navigate(`/journal/${reversal.id}`);
    },
    onError: (error) => toast.error("Could not reverse entry", errorMessage(error)),
  });

  return (
    <div className="flex flex-col gap-6 animate-fade-up">
      <QueryBoundary query={entry} loadingLabel="Opening entry…">
        {(row) => {
          const facts: DetailItem[] = [
            { label: "Entry number", value: <span className="figure text-ink">{row.entry_number}</span> },
            { label: "Voucher type", value: VOUCHER_TYPE_LABELS[row.voucher_type] },
            { label: "Entry date", value: formatDate(row.entry_date) },
            { label: "Posting date", value: formatDate(row.posting_date) },
            { label: "Reference", value: row.reference || "—" },
            { label: "Status", value: <StatusPill status={row.status} /> },
            { label: "Posted at", value: formatDateTime(row.posted_at) },
            {
              label: "Reversal of",
              value:
                row.reversal_of && row.reversal_of_number ? (
                  <Link to={`/journal/${row.reversal_of}`} className="text-primary hover:underline">
                    {row.reversal_of_number}
                  </Link>
                ) : (
                  "—"
                ),
            },
            { label: "Narration", value: row.narration || "—", wide: true },
          ];

          return (
            <>
              <Link to="/journal" className="inline-flex w-fit items-center gap-1 text-[13px] text-muted hover:text-ink">
                <ArrowLeft className="h-3.5 w-3.5" />
                Back to journal
              </Link>

              <PageHeader
                eyebrow="Journal entry"
                title={row.entry_number}
                description={`${formatDate(row.entry_date)} · ${VOUCHER_TYPE_LABELS[row.voucher_type]}`}
                actions={
                  canWrite && (
                    <>
                      {row.status === "DRAFT" && (
                        <Button variant="primary" leftIcon={<CheckCircle2 />} onClick={() => setConfirmPost(true)}>
                          Post entry
                        </Button>
                      )}
                      {row.status === "POSTED" && (
                        <Button variant="outline" leftIcon={<RotateCcw />} onClick={() => setReverseOpen(true)}>
                          Reverse entry
                        </Button>
                      )}
                    </>
                  )
                }
              />

              {row.is_reversed && (
                <Alert tone="warning" title="Reversed">
                  This entry has been reversed — see {row.reversal_of_number}.
                </Alert>
              )}

              {row.status === "DRAFT" && (
                <Alert tone="info" title="Draft">
                  This entry is still a draft. Posting it makes it permanent — posted entries can never be
                  edited, only reversed.
                </Alert>
              )}

              <Card>
                <CardBody>
                  <DetailList items={facts} />
                </CardBody>
              </Card>

              <Card className="overflow-hidden">
                <CardHeader>
                  <CardTitle>Lines</CardTitle>
                </CardHeader>
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[640px] border-collapse text-[13px]">
                    <thead>
                      <tr className="border-b border-line-strong bg-surface-muted">
                        <th className="w-10 px-3 py-2 text-left text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">#</th>
                        <th className="px-3 py-2 text-left text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">Account</th>
                        <th className="px-3 py-2 text-left text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">Description</th>
                        <th className="w-32 px-3 py-2 text-right text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">Debit</th>
                        <th className="w-32 px-3 py-2 text-right text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">Credit</th>
                      </tr>
                    </thead>
                    <tbody>
                      {row.lines.map((line) => (
                        <tr key={line.line_no} className="border-b border-line last:border-0">
                          <td className="px-3 py-2.5 figure text-faint">{line.line_no}</td>
                          <td className="px-3 py-2.5 text-ink-soft">
                            <span className="figure text-[12.5px] text-muted">{line.account_code}</span> — {line.account_name}
                          </td>
                          <td className="px-3 py-2.5 text-muted">{line.description || "—"}</td>
                          <td className="px-3 py-2.5 text-right">
                            <Money value={line.debit} dimZero />
                          </td>
                          <td className="px-3 py-2.5 text-right">
                            <Money value={line.credit} dimZero />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                    <tfoot className="border-t-2 border-line-strong bg-surface-muted font-medium text-ink">
                      <tr>
                        <td className="px-3 py-2.5" colSpan={3}>
                          Total
                        </td>
                        <td className="px-3 py-2.5 text-right">
                          <Money value={row.total_debit} />
                        </td>
                        <td className="px-3 py-2.5 text-right">
                          <Money value={row.total_credit} />
                        </td>
                      </tr>
                    </tfoot>
                  </table>
                </div>
              </Card>

              <ConfirmDialog
                open={confirmPost}
                onOpenChange={setConfirmPost}
                title="Post this entry?"
                description="Posting moves it into the ledger and can no longer be undone — a posted entry can only be reversed."
                confirmLabel="Post entry"
                loading={postEntry.isPending}
                onConfirm={() => postEntry.mutate()}
              />

              <ReverseDialog
                open={reverseOpen}
                onOpenChange={setReverseOpen}
                submitting={reverse.isPending}
                onSubmit={(payload) => reverse.mutate(payload)}
              />
            </>
          );
        }}
      </QueryBoundary>
    </div>
  );
}

function ReverseDialog({
  open,
  onOpenChange,
  submitting,
  onSubmit,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  submitting: boolean;
  onSubmit: (payload: ReverseEntryPayload) => void;
}) {
  const [reversalDate, setReversalDate] = useState(todayISO());
  const [narration, setNarration] = useState("");

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!next) {
          setReversalDate(todayISO());
          setNarration("");
        }
        onOpenChange(next);
      }}
    >
      <DialogContent size="sm">
        <DialogHeader
          title="Reverse this entry"
          description="A mirror-image entry is posted. The original is left untouched."
        />
        <DialogBody className="flex flex-col gap-4">
          <Field label="Reversal date" hint="Optional — defaults to today.">
            <Input type="date" value={reversalDate} onChange={(event) => setReversalDate(event.target.value)} />
          </Field>
          <Field label="Narration" hint="Optional">
            <Textarea rows={2} value={narration} onChange={(event) => setNarration(event.target.value)} />
          </Field>
        </DialogBody>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)} disabled={submitting}>
            Cancel
          </Button>
          <Button
            variant="primary"
            loading={submitting}
            onClick={() =>
              onSubmit({
                reversal_date: reversalDate || undefined,
                narration: narration.trim() || undefined,
              })
            }
          >
            Reverse entry
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
