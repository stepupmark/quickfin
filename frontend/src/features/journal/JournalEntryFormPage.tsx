import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

import { AccountSelect } from "@/components/common/selects";
import { Badge } from "@/components/ui/Badge";
import { Button, IconButton } from "@/components/ui/Button";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { Switch } from "@/components/ui/Checkbox";
import { Field } from "@/components/ui/Field";
import { Input, Textarea } from "@/components/ui/Input";
import { Money } from "@/components/ui/MoneyText";
import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import { toast } from "@/components/ui/Toaster";
import { useAuth } from "@/features/auth/AuthProvider";
import { journalApi, type CreateJournalEntryPayload } from "@/features/journal/api";
import type { VoucherType } from "@/lib/api/models";
import { todayISO } from "@/lib/dates";
import { errorMessage, fieldErrors } from "@/lib/errors";
import { decimalString, formatMoney, sumDecimals, toDecimal } from "@/lib/money";
import { VOUCHER_TYPE_OPTIONS } from "@/lib/options";

interface Line {
  key: string;
  account: string;
  debit: string;
  credit: string;
  description: string;
}

function newLineKey(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `line-${Math.random().toString(36).slice(2)}`;
}

function emptyLine(): Line {
  return { key: newLineKey(), account: "", debit: "", credit: "", description: "" };
}

/** A line is valid when it has an account and exactly one non-zero side. */
function lineError(line: Line): string | undefined {
  if (!line.account) return "Choose an account.";
  const hasDebit = toDecimal(line.debit).gt(0);
  const hasCredit = toDecimal(line.credit).gt(0);
  if (hasDebit === hasCredit) return "Enter exactly one of debit or credit.";
  return undefined;
}

export default function JournalEntryFormPage() {
  const { canWrite } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [entryDate, setEntryDate] = useState(todayISO());
  const [voucherType, setVoucherType] = useState<VoucherType>("JOURNAL");
  const [reference, setReference] = useState("");
  const [narration, setNarration] = useState("");
  const [post, setPost] = useState(false);
  const [postingDate, setPostingDate] = useState("");
  const [lines, setLines] = useState<Line[]>(() => [emptyLine(), emptyLine()]);
  const [attempted, setAttempted] = useState(false);

  const totals = useMemo(() => {
    const debit = sumDecimals(lines.map((line) => line.debit));
    const credit = sumDecimals(lines.map((line) => line.credit));
    return { debit, credit, difference: debit.minus(credit) };
  }, [lines]);

  const balanced = totals.difference.isZero();

  const create = useMutation({
    mutationFn: journalApi.create,
    onSuccess: (entry) => {
      void queryClient.invalidateQueries({ queryKey: ["journal-entries"] });
      toast.success(entry.status === "POSTED" ? "Entry posted" : "Draft saved", entry.entry_number);
      navigate(`/journal/${entry.id}`);
    },
    onError: (error) => toast.error("Could not save entry", errorMessage(error)),
  });

  const serverErrors = fieldErrors(create.error);

  function updateLine(index: number, patch: Partial<Line>) {
    setLines((previous) => previous.map((line, i) => (i === index ? { ...line, ...patch } : line)));
  }

  function addLine() {
    setLines((previous) => [...previous, emptyLine()]);
  }

  function removeLine(index: number) {
    setLines((previous) => previous.filter((_, i) => i !== index));
  }

  function handleSubmit() {
    setAttempted(true);
    if (lines.length < 2) {
      toast.error("Entry needs more lines", "A journal entry needs at least two lines.");
      return;
    }
    if (!balanced) return;
    if (lines.some((line) => lineError(line) !== undefined)) {
      toast.error("Check the entry", "Every line needs an account and exactly one of debit or credit.");
      return;
    }

    const payload: CreateJournalEntryPayload = {
      entry_date: entryDate,
      voucher_type: voucherType,
      narration: narration.trim() || undefined,
      reference: reference.trim() || undefined,
      post,
      ...(post && postingDate ? { posting_date: postingDate } : {}),
      lines: lines.map((line) => ({
        account: line.account,
        ...(toDecimal(line.debit).gt(0) ? { debit: decimalString(line.debit) } : {}),
        ...(toDecimal(line.credit).gt(0) ? { credit: decimalString(line.credit) } : {}),
        description: line.description.trim() || undefined,
      })),
    };
    create.mutate(payload);
  }

  return (
    <div className="flex flex-col gap-6 animate-fade-up">
      <PageHeader
        eyebrow="Ledger"
        title="New journal entry"
        description="Debits must equal credits. Save it as a draft to revisit, or post it straight to the ledger."
        actions={
          <>
            <Button variant="ghost" onClick={() => navigate("/journal")} disabled={create.isPending}>
              Cancel
            </Button>
            <Button
              variant="primary"
              loading={create.isPending}
              disabled={!balanced || !canWrite}
              onClick={handleSubmit}
            >
              {post ? "Post entry" : "Save draft"}
            </Button>
          </>
        }
      />

      <Card>
        <CardBody className="flex flex-col gap-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <Field label="Entry date" required error={serverErrors.entry_date}>
              <Input type="date" value={entryDate} onChange={(event) => setEntryDate(event.target.value)} />
            </Field>
            <Field label="Voucher type" required error={serverErrors.voucher_type}>
              <Select
                value={voucherType}
                onValueChange={(value) => setVoucherType(value as VoucherType)}
                options={VOUCHER_TYPE_OPTIONS}
              />
            </Field>
            <Field label="Reference" hint="Optional" error={serverErrors.reference}>
              <Input value={reference} onChange={(event) => setReference(event.target.value)} placeholder="e.g. INV-2043" />
            </Field>
          </div>

          <Field label="Narration" hint="Optional" error={serverErrors.narration}>
            <Textarea rows={2} value={narration} onChange={(event) => setNarration(event.target.value)} />
          </Field>

          <div className="flex flex-col gap-3 border-t border-line pt-4 sm:flex-row sm:items-start sm:justify-between">
            <label className="flex items-center gap-2.5 text-[13px] text-ink-soft">
              <Switch checked={post} onCheckedChange={setPost} label="Post immediately" />
              <span>
                Post immediately
                <span className="block text-[12px] text-faint">
                  Off saves a draft you can post later. Posted entries are permanent.
                </span>
              </span>
            </label>
            {post && (
              <Field label="Posting date" hint="Optional" error={serverErrors.posting_date} className="w-full sm:w-48">
                <Input type="date" value={postingDate} onChange={(event) => setPostingDate(event.target.value)} />
              </Field>
            )}
          </div>
        </CardBody>
      </Card>

      <Card className="overflow-hidden">
        <CardHeader>
          <CardTitle>Lines</CardTitle>
          <Button variant="outline" size="sm" leftIcon={<Plus />} onClick={addLine}>
            Add line
          </Button>
        </CardHeader>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[760px] border-collapse text-[13px]">
            <thead>
              <tr className="border-b border-line-strong bg-surface-muted">
                <th className="w-10 px-3 py-2 text-left text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">#</th>
                <th className="px-3 py-2 text-left text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">Account</th>
                <th className="w-40 px-3 py-2 text-right text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">Debit</th>
                <th className="w-40 px-3 py-2 text-right text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">Credit</th>
                <th className="px-3 py-2 text-left text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">Description</th>
                <th className="w-12 px-3 py-2" />
              </tr>
            </thead>
            <tbody>
              {lines.map((line, index) => {
                const error = attempted ? lineError(line) : undefined;
                return (
                  <tr key={line.key} className="border-b border-line align-top last:border-0">
                    <td className="px-3 py-2.5 figure text-faint">{index + 1}</td>
                    <td className="px-3 py-2.5">
                      <AccountSelect
                        value={line.account}
                        onChange={(value) => updateLine(index, { account: value })}
                        aria-invalid={!!error}
                      />
                      {error && <p className="mt-1 text-[12px] text-danger">{error}</p>}
                    </td>
                    <td className="px-3 py-2.5">
                      <Input
                        className="figure text-right"
                        inputMode="decimal"
                        placeholder="0.00"
                        value={line.debit}
                        onChange={(event) => updateLine(index, { debit: event.target.value, credit: "" })}
                      />
                    </td>
                    <td className="px-3 py-2.5">
                      <Input
                        className="figure text-right"
                        inputMode="decimal"
                        placeholder="0.00"
                        value={line.credit}
                        onChange={(event) => updateLine(index, { credit: event.target.value, debit: "" })}
                      />
                    </td>
                    <td className="px-3 py-2.5">
                      <Input
                        placeholder="Line description (optional)"
                        value={line.description}
                        onChange={(event) => updateLine(index, { description: event.target.value })}
                      />
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <IconButton
                        label="Remove line"
                        size="sm"
                        variant="ghost"
                        disabled={lines.length === 1}
                        onClick={() => removeLine(index)}
                      >
                        <Trash2 />
                      </IconButton>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {attempted && lines.length < 2 && (
          <p className="px-4 py-2 text-[12px] text-danger">A journal entry needs at least two lines.</p>
        )}

        <div className="flex flex-wrap items-center justify-between gap-4 border-t-2 border-line-strong bg-surface-muted px-4 py-3">
          <div className="flex flex-wrap items-center gap-6">
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-[0.12em] text-faint">Total debit</div>
              <Money value={totals.debit} className="text-[15px] text-ink" />
            </div>
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-[0.12em] text-faint">Total credit</div>
              <Money value={totals.credit} className="text-[15px] text-ink" />
            </div>
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-[0.12em] text-faint">Difference</div>
              <Money value={totals.difference} tone={balanced ? "success" : "danger"} className="text-[15px]" />
            </div>
          </div>
          {balanced ? (
            <Badge tone="success">Balanced</Badge>
          ) : (
            <Badge tone="danger">Out of balance by {formatMoney(totals.difference.abs())}</Badge>
          )}
        </div>
      </Card>
    </div>
  );
}
