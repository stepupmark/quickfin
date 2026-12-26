import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { useNavigate, useParams } from "react-router-dom";
import { z } from "zod";

import { QueryBoundary } from "@/components/common/QueryBoundary";
import { AccountSelect, CustomerSelect, SupplierSelect } from "@/components/common/selects";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardFooter } from "@/components/ui/Card";
import { Field } from "@/components/ui/Field";
import { Input, Textarea } from "@/components/ui/Input";
import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import { SegmentedControl, type SegmentedOption } from "@/components/ui/Tabs";
import { toast } from "@/components/ui/Toaster";
import { paymentsApi, type PaymentPayload } from "@/features/payments/api";
import type { Payment, PaymentMode, PaymentType } from "@/lib/api/models";
import { qk } from "@/lib/api/queryKeys";
import { todayISO } from "@/lib/dates";
import { errorMessage, fieldErrors } from "@/lib/errors";
import { toDecimal } from "@/lib/money";
import { PAYMENT_MODE_OPTIONS } from "@/lib/options";

const TYPE_OPTIONS: SegmentedOption<PaymentType>[] = [
  { value: "RECEIPT", label: "Receipt · money in" },
  { value: "PAYMENT", label: "Payment · money out" },
];

function isPositiveDecimal(value: string): boolean {
  const trimmed = value.trim();
  return /^\d+(\.\d+)?$/.test(trimmed) && toDecimal(trimmed).gt(0);
}

const schema = z
  .object({
    payment_type: z.enum(["RECEIPT", "PAYMENT"]),
    payment_date: z.string().min(1, "Choose a date."),
    amount: z.string().refine(isPositiveDecimal, "Enter a positive amount."),
    customer: z.string(),
    supplier: z.string(),
    mode: z.enum(["CASH", "BANK", "UPI", "CHEQUE", "CARD", "OTHER"]),
    bank_account: z.string(),
    instrument_no: z.string(),
    reference: z.string(),
    narration: z.string(),
  })
  .superRefine((values, ctx) => {
    if (values.payment_type === "RECEIPT" && !values.customer) {
      ctx.addIssue({ code: z.ZodIssueCode.custom, path: ["customer"], message: "Choose the customer." });
    }
    if (values.payment_type === "PAYMENT" && !values.supplier) {
      ctx.addIssue({ code: z.ZodIssueCode.custom, path: ["supplier"], message: "Choose the supplier." });
    }
  });

type FormValues = z.infer<typeof schema>;

export default function PaymentFormPage() {
  const { id } = useParams();
  const isEdit = Boolean(id);

  const detail = useQuery({
    queryKey: qk.payments.detail(id ?? ""),
    queryFn: () => paymentsApi.retrieve(id ?? ""),
    enabled: isEdit,
  });

  if (isEdit) {
    return (
      <QueryBoundary query={detail} loadingLabel="Opening payment…">
        {(payment) => <PaymentForm payment={payment} />}
      </QueryBoundary>
    );
  }

  return <PaymentForm payment={null} />;
}

function PaymentForm({ payment }: { payment: Payment | null }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const {
    register,
    handleSubmit,
    setValue,
    watch,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      payment_type: payment?.payment_type ?? "RECEIPT",
      payment_date: payment?.payment_date ?? todayISO(),
      amount: payment?.amount ?? "",
      customer: payment?.customer ?? "",
      supplier: payment?.supplier ?? "",
      mode: payment?.mode ?? "BANK",
      bank_account: payment?.bank_account ?? "",
      instrument_no: payment?.instrument_no ?? "",
      reference: payment?.reference ?? "",
      narration: payment?.narration ?? "",
    },
  });

  const paymentType = watch("payment_type");
  const mode = watch("mode");
  const bankAccount = watch("bank_account");
  const customer = watch("customer");
  const supplier = watch("supplier");
  const isReceipt = paymentType === "RECEIPT";

  const save = useMutation({
    mutationFn: (payload: PaymentPayload) =>
      payment ? paymentsApi.update(payment.id, payload) : paymentsApi.create(payload),
    onSuccess: (result) => {
      void queryClient.invalidateQueries({ queryKey: ["payments"] });
      toast.success(payment ? "Payment updated" : "Payment recorded");
      navigate(`/payments/${result.id}`);
    },
    onError: (error) =>
      toast.error(payment ? "Could not update payment" : "Could not record payment", errorMessage(error)),
  });

  const serverErrors = fieldErrors(save.error);

  function submit(values: FormValues) {
    const payload: PaymentPayload = {
      payment_type: values.payment_type,
      payment_date: values.payment_date,
      amount: values.amount.trim(),
      mode: values.mode,
      bank_account: values.bank_account || null,
      instrument_no: values.instrument_no.trim() || undefined,
      reference: values.reference.trim() || undefined,
      narration: values.narration.trim() || undefined,
      ...(values.payment_type === "RECEIPT"
        ? { customer: values.customer || undefined }
        : { supplier: values.supplier || undefined }),
    };
    save.mutate(payload);
  }

  return (
    <form onSubmit={handleSubmit(submit)} className="flex flex-col gap-6 animate-fade-up">
      <PageHeader
        eyebrow="Money"
        title={payment ? "Edit payment" : "Record payment"}
        description={
          payment
            ? "Update the details of this draft payment before it is posted."
            : "Record money received from a customer against invoices, or paid to a supplier against bills."
        }
      />

      <Card>
        <CardBody className="grid grid-cols-1 gap-5 sm:grid-cols-2">
          <Field label="Type" required hint="A receipt brings money in; a payment sends it out.">
            <SegmentedControl
              value={paymentType}
              onChange={(value) => {
                setValue("payment_type", value, { shouldValidate: true });
                if (value === "RECEIPT") setValue("supplier", "");
                else setValue("customer", "");
              }}
              options={TYPE_OPTIONS}
            />
          </Field>

          <Field label="Date" required error={errors.payment_date?.message ?? serverErrors.payment_date}>
            <Input type="date" {...register("payment_date")} />
          </Field>

          <Field
            label="Amount"
            required
            hint="The full amount received or paid."
            error={errors.amount?.message ?? serverErrors.amount}
          >
            <Input className="figure" inputMode="decimal" placeholder="0.00" {...register("amount")} />
          </Field>

          <Field
            label={isReceipt ? "Customer" : "Supplier"}
            required
            error={
              isReceipt
                ? errors.customer?.message ?? serverErrors.customer
                : errors.supplier?.message ?? serverErrors.supplier
            }
          >
            {isReceipt ? (
              <CustomerSelect
                value={customer}
                onChange={(value) => setValue("customer", value, { shouldValidate: true })}
              />
            ) : (
              <SupplierSelect
                value={supplier}
                onChange={(value) => setValue("supplier", value, { shouldValidate: true })}
              />
            )}
          </Field>

          <Field label="Mode" error={serverErrors.mode}>
            <Select
              value={mode}
              onValueChange={(value) => setValue("mode", value as PaymentMode)}
              options={PAYMENT_MODE_OPTIONS}
            />
          </Field>

          <Field
            label="Bank / cash account"
            hint="Optional — the account the money moved through."
            error={serverErrors.bank_account}
          >
            <AccountSelect
              accountType="ASSET"
              value={bankAccount}
              onChange={(value) => setValue("bank_account", value)}
            />
          </Field>

          <Field label="Instrument no." hint="Optional — cheque or UTR number." error={serverErrors.instrument_no}>
            <Input className="figure" placeholder="e.g. 004512" {...register("instrument_no")} />
          </Field>

          <Field label="Reference" hint="Optional." error={serverErrors.reference}>
            <Input placeholder="e.g. against INV-0042" {...register("reference")} />
          </Field>

          <Field label="Narration" hint="Optional note for the ledger." error={serverErrors.narration} className="sm:col-span-2">
            <Textarea rows={2} {...register("narration")} />
          </Field>
        </CardBody>

        <CardFooter>
          <Button type="button" variant="ghost" onClick={() => navigate("/payments")} disabled={save.isPending}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" loading={save.isPending}>
            {payment ? "Save changes" : "Record payment"}
          </Button>
        </CardFooter>
      </Card>
    </form>
  );
}
