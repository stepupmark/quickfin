import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Save } from "lucide-react";
import { useState, type ReactNode } from "react";
import { useNavigate, useParams } from "react-router-dom";

import { QueryBoundary } from "@/components/common/QueryBoundary";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { Checkbox } from "@/components/ui/Checkbox";
import { Alert } from "@/components/ui/Feedback";
import { Field } from "@/components/ui/Field";
import { Input, Textarea } from "@/components/ui/Input";
import { Money } from "@/components/ui/MoneyText";
import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import { toast } from "@/components/ui/Toaster";
import { useAuth } from "@/features/auth/AuthProvider";
import type { SupplyType } from "@/lib/api/models";
import type { Paginated } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { inputDateValue, todayISO } from "@/lib/dates";
import { errorMessage, fieldErrors } from "@/lib/errors";
import { INDIAN_STATES, SUPPLY_TYPE_LABELS } from "@/lib/options";

import type { DocumentPayload } from "./api";
import { DocumentLineEditor, makeLine, toLinePayload, type EditableLine } from "./DocumentLineEditor";
import {
  DOCUMENT_KINDS,
  DOCUMENT_QUERY_KEYS,
  previewDocument,
  useTaxRateMap,
  type DocumentKind,
  type DocumentKindConfig,
  type DocumentView,
} from "./shared";

const EMPTY_PAGE: Paginated<DocumentView> = {
  count: 0,
  num_pages: 0,
  page: 1,
  page_size: 0,
  next: null,
  previous: null,
  results: [],
};

function capFirst(value: string): string {
  return value.charAt(0).toUpperCase() + value.slice(1);
}

export function DocumentFormPage({ kindKey }: { kindKey: DocumentKind }) {
  const config = DOCUMENT_KINDS[kindKey];
  const { id } = useParams<{ id: string }>();
  const keys = DOCUMENT_QUERY_KEYS[config.queryKeyRoot];

  const documentQuery = useQuery({
    queryKey: keys.detail(id ?? "new"),
    queryFn: () => config.api.retrieve(id as string),
    enabled: Boolean(id),
  });

  if (id) {
    return (
      <QueryBoundary query={documentQuery} loadingLabel="Opening document…">
        {(document) => <DocumentForm config={config} document={document} />}
      </QueryBoundary>
    );
  }

  return <DocumentForm config={config} document={null} />;
}

function DocumentForm({ config, document }: { config: DocumentKindConfig; document: DocumentView | null }) {
  const editing = Boolean(document);
  const id = document?.id;
  const { canWrite, activeMembership } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const rateMap = useTaxRateMap();

  const isCreditNote = config.key === "credit-note";
  const orgState = activeMembership?.state_code ?? "";

  const [documentDate, setDocumentDate] = useState(document?.document_date ?? todayISO());
  const [dueDate, setDueDate] = useState(inputDateValue(document?.due_date));
  const [placeOfSupply, setPlaceOfSupply] = useState(document?.place_of_supply ?? orgState);
  const [reference, setReference] = useState(document?.reference ?? "");
  const [narration, setNarration] = useState(document?.narration ?? "");
  const [terms, setTerms] = useState(document?.terms ?? "");

  const [customer, setCustomer] = useState(document?.customer ?? "");
  const [supplier, setSupplier] = useState(document?.supplier ?? "");
  const [supplierBillNo, setSupplierBillNo] = useState(document?.supplier_bill_no ?? "");
  const [supplierBillDate, setSupplierBillDate] = useState(inputDateValue(document?.supplier_bill_date));
  const [itcEligible, setItcEligible] = useState(document?.itc_eligible ?? true);
  const [reverseCharge, setReverseCharge] = useState(document?.reverse_charge ?? false);
  const [linked, setLinked] = useState((isCreditNote ? document?.against_invoice : document?.against_bill) ?? "");

  const [lines, setLines] = useState<EditableLine[]>(() =>
    document
      ? document.lines.map((line) => ({
          key: line.id,
          item_name: line.item_name,
          description: line.description,
          hsn_code: line.hsn_code,
          quantity: line.quantity,
          uom: line.uom,
          unit_price: line.unit_price,
          discount: line.discount,
          tax_rate: line.tax_rate,
          revenue_account: line.revenue_account,
          expense_account: line.expense_account,
        }))
      : [makeLine(config.isSales)],
  );
  const [lineError, setLineError] = useState("");

  const linkQuery = useQuery({
    queryKey: config.linkFrom ? config.linkFrom.queryKey : ["document-link", "none"],
    queryFn: async () => (config.linkFrom ? config.linkFrom.list() : EMPTY_PAGE),
    enabled: Boolean(config.linkFrom),
  });

  const PartySelect = config.partySelect;
  const supplyType: SupplyType =
    placeOfSupply && orgState && placeOfSupply !== orgState ? "INTER_STATE" : "INTRA_STATE";
  const preview = previewDocument(lines, rateMap, supplyType);

  const save = useMutation({
    mutationFn: (payload: DocumentPayload) =>
      id ? config.api.update(id, payload) : config.api.create(payload),
    onSuccess: (result) => {
      void queryClient.invalidateQueries({ queryKey: [config.queryKeyRoot] });
      toast.success(editing ? "Changes saved" : `${capFirst(config.singular)} created`, result.number);
      navigate(`${config.basePath}/${result.id}`);
    },
    onError: (error) => toast.error("Could not save", errorMessage(error)),
  });

  const errors = fieldErrors(save.error);

  function handleSubmit() {
    if (config.isSales && !customer) {
      toast.error("Choose a customer", "Every sales document names a customer.");
      return;
    }
    if (!config.isSales && !supplier) {
      toast.error("Choose a supplier", "Every purchase document names a supplier.");
      return;
    }
    if (lines.length === 0) {
      toast.error("Add at least one line", "A document needs at least one line item.");
      return;
    }
    const blankIndex = lines.findIndex((line) => !line.item_name.trim());
    if (blankIndex >= 0) {
      setLineError(`Line ${blankIndex + 1} needs an item name.`);
      toast.error("A line is missing its item name");
      return;
    }
    setLineError("");

    const payload: DocumentPayload = {
      document_date: documentDate,
      due_date: dueDate || null,
      place_of_supply: placeOfSupply,
      reference,
      narration,
      terms,
      lines: lines.map(toLinePayload),
    };

    if (config.isSales) {
      payload.customer = customer;
    } else {
      payload.supplier = supplier;
      payload.supplier_bill_no = supplierBillNo;
      payload.supplier_bill_date = supplierBillDate || null;
      payload.itc_eligible = itcEligible;
      payload.reverse_charge = reverseCharge;
    }

    if (config.linkFrom) {
      if (config.isSales) payload.against_invoice = linked || null;
      else payload.against_bill = linked || null;
    }

    save.mutate(payload);
  }

  const linkOptions = (linkQuery.data?.results ?? []).map((row) => ({ value: row.id, label: row.number }));

  return (
    <div className="flex flex-col gap-6 animate-fade-up">
      <PageHeader
        eyebrow={config.eyebrow}
        title={editing ? `Edit ${config.singular}` : `New ${config.singular}`}
        description={config.description}
        actions={
          <>
            <Button variant="ghost" leftIcon={<ArrowLeft />} onClick={() => navigate(config.basePath)}>
              Cancel
            </Button>
            <Button
              variant="primary"
              leftIcon={<Save />}
              loading={save.isPending}
              disabled={!canWrite}
              onClick={handleSubmit}
            >
              {editing ? "Save changes" : `Create ${config.singular}`}
            </Button>
          </>
        }
      />

      {!canWrite && (
        <Alert tone="warning" title="Read-only access">
          Your role cannot create or change documents. Ask an accountant or the owner to make this change.
        </Alert>
      )}

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="flex flex-col gap-6">
          <Card>
            <CardHeader>
              <CardTitle>Details</CardTitle>
            </CardHeader>
            <CardBody className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <Field label={config.numberLabel} hint={editing ? "Links to the document" : "Assigned on save"}>
                <Input className="figure" value={document?.number ?? "Auto"} readOnly disabled />
              </Field>

              <Field label="Document date" required error={errors.document_date}>
                <Input type="date" value={documentDate} onChange={(event) => setDocumentDate(event.target.value)} />
              </Field>

              <Field label="Due date" hint="Optional" error={errors.due_date}>
                <Input type="date" value={dueDate} onChange={(event) => setDueDate(event.target.value)} />
              </Field>

              <Field label="Place of supply" error={errors.place_of_supply}>
                <Select
                  value={placeOfSupply}
                  onValueChange={setPlaceOfSupply}
                  options={INDIAN_STATES}
                  placeholder="Select state"
                  emptyLabel="Select state"
                />
              </Field>

              <Field label={config.partyLabel} required error={errors.customer ?? errors.supplier}>
                <PartySelect
                  value={config.isSales ? customer : supplier}
                  onChange={config.isSales ? setCustomer : setSupplier}
                  aria-invalid={Boolean(errors.customer ?? errors.supplier)}
                />
              </Field>

              {config.linkFrom && (
                <Field label={config.linkFrom.label} hint="Optional" error={errors.against_invoice ?? errors.against_bill}>
                  <Select
                    value={linked}
                    onValueChange={setLinked}
                    options={linkOptions}
                    placeholder={linkQuery.isLoading ? "Loading…" : config.linkFrom.label}
                    emptyLabel="Not linked"
                    disabled={linkQuery.isLoading}
                  />
                </Field>
              )}

              {!config.isSales && (
                <>
                  <Field label="Supplier bill no." error={errors.supplier_bill_no}>
                    <Input
                      className="figure"
                      value={supplierBillNo}
                      onChange={(event) => setSupplierBillNo(event.target.value)}
                      placeholder="Vendor's reference"
                    />
                  </Field>
                  <Field label="Supplier bill date" error={errors.supplier_bill_date}>
                    <Input
                      type="date"
                      value={supplierBillDate}
                      onChange={(event) => setSupplierBillDate(event.target.value)}
                    />
                  </Field>
                </>
              )}

              <Field label="Reference" hint="Optional" error={errors.reference}>
                <Input
                  value={reference}
                  onChange={(event) => setReference(event.target.value)}
                  placeholder="PO number, order ref…"
                />
              </Field>

              <Field label="Narration" hint="Optional" className="sm:col-span-2">
                <Textarea rows={2} value={narration} onChange={(event) => setNarration(event.target.value)} />
              </Field>

              <Field label="Terms" hint="Optional" className="sm:col-span-2">
                <Textarea rows={2} value={terms} onChange={(event) => setTerms(event.target.value)} />
              </Field>

              {!config.isSales && (
                <div className="flex flex-wrap gap-5 sm:col-span-2">
                  <label className="flex items-center gap-2 text-[13px] text-ink-soft">
                    <Checkbox checked={itcEligible} onCheckedChange={(checked) => setItcEligible(checked === true)} />
                    Input tax credit eligible
                  </label>
                  <label className="flex items-center gap-2 text-[13px] text-ink-soft">
                    <Checkbox checked={reverseCharge} onCheckedChange={(checked) => setReverseCharge(checked === true)} />
                    Reverse charge
                  </label>
                </div>
              )}
            </CardBody>
          </Card>

          <div className="flex flex-col gap-2">
            <DocumentLineEditor lines={lines} onChange={setLines} isSales={config.isSales} />
            {lineError && <p className="text-[12px] text-danger">{lineError}</p>}
            {errors.lines && <p className="text-[12px] text-danger">{errors.lines}</p>}
          </div>
        </div>

        <Card className="self-start xl:sticky xl:top-20">
          <CardHeader>
            <CardTitle>Summary</CardTitle>
          </CardHeader>
          <CardBody className="flex flex-col">
            <SummaryRow label="Taxable value">
              <Money value={preview.taxable} />
            </SummaryRow>
            {supplyType === "INTRA_STATE" ? (
              <>
                <SummaryRow label="CGST">
                  <Money value={preview.cgst} dimZero />
                </SummaryRow>
                <SummaryRow label="SGST">
                  <Money value={preview.sgst} dimZero />
                </SummaryRow>
              </>
            ) : (
              <SummaryRow label="IGST">
                <Money value={preview.igst} dimZero />
              </SummaryRow>
            )}
            {!preview.cess.isZero() && (
              <SummaryRow label="Cess">
                <Money value={preview.cess} dimZero />
              </SummaryRow>
            )}
            <div className="my-2 h-px bg-line" />
            <SummaryRow label="Tax total">
              <Money value={preview.taxTotal} />
            </SummaryRow>
            <SummaryRow label="Grand total" strong>
              <Money value={preview.grandTotal} />
            </SummaryRow>
            <p className="mt-3 text-[11px] leading-relaxed text-faint">
              Preview — confirmed on save. The server recomputes every total and applies rounding.
            </p>
            <p className="text-[11px] text-faint">Supply type: {SUPPLY_TYPE_LABELS[supplyType]}</p>
          </CardBody>
        </Card>
      </div>
    </div>
  );
}

function SummaryRow({ label, children, strong }: { label: string; children: ReactNode; strong?: boolean }) {
  return (
    <div className="flex items-baseline justify-between gap-4 py-1">
      <span className={cn("text-[13px]", strong ? "font-medium text-ink" : "text-muted")}>{label}</span>
      <span className={cn(strong ? "font-semibold text-ink" : "text-ink-soft")}>{children}</span>
    </div>
  );
}
