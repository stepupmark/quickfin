import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { z } from "zod";

import { Alert } from "@/components/ui/Feedback";
import { Button } from "@/components/ui/Button";
import { Field, FieldGroup } from "@/components/ui/Field";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { toast } from "@/components/ui/Toaster";
import { errorMessage, isApiError } from "@/lib/errors";
import { INDIAN_STATES, ORGANIZATION_TYPE_OPTIONS } from "@/lib/options";

import { AuthShell } from "./AuthShell";
import { useAuth } from "./AuthProvider";

const schema = z.object({
  full_name: z.string().min(1, "Enter your name."),
  email: z.string().min(1, "Enter your email address.").email("Enter a valid email address."),
  password: z.string().min(8, "Use at least 8 characters."),
  organization_name: z.string().min(1, "Name the company you are opening books for."),
  organization_type: z.enum(["STANDALONE", "CA_FIRM"]),
  state_code: z.string().min(1, "Choose the state of registration."),
  gstin: z.string().optional(),
});

type FormValues = z.infer<typeof schema>;

export default function RegisterPage() {
  const { register: registerUser } = useAuth();
  const navigate = useNavigate();
  const [formError, setFormError] = useState<string | null>(null);
  const [organizationType, setOrganizationType] = useState<"STANDALONE" | "CA_FIRM">("STANDALONE");
  const [stateCode, setStateCode] = useState("27");

  const {
    register,
    handleSubmit,
    setError,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      full_name: "",
      email: "",
      password: "",
      organization_name: "",
      organization_type: "STANDALONE",
      state_code: "27",
      gstin: "",
    },
  });

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      await registerUser({
        email: values.email,
        password: values.password,
        full_name: values.full_name,
        organization_name: values.organization_name,
        organization_type: values.organization_type,
        state_code: values.state_code,
        gstin: values.gstin?.trim() || undefined,
      });
      toast.success("Company created", "You are signed in as its Super Admin.");
      navigate("/", { replace: true });
    } catch (error) {
      const message = errorMessage(error, "Could not create the company.");
      setFormError(message);
      if (isApiError(error) && error.details) {
        for (const [field, detail] of Object.entries(error.details)) {
          if (field in schema.shape) {
            setError(field as keyof FormValues, { message: String(detail) });
          }
        }
      }
      toast.error("Registration failed", message);
    }
  });

  return (
    <AuthShell
      eyebrow="Create a company"
      title="Open a new set of books."
      subtitle="This creates your account, the company, and makes you its Super Admin. Add colleagues and client books later."
      footer={
        <>
          Already have an account?{" "}
          <Link to="/login" className="font-medium text-primary underline-offset-4 hover:underline">
            Sign in
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} className="flex flex-col gap-5" noValidate>
        {formError && <Alert tone="danger" title="Could not create the company">{formError}</Alert>}

        <FieldGroup title="Your account">
          <Field label="Full name" htmlFor="full_name" required error={errors.full_name?.message}>
            <Input id="full_name" autoComplete="name" autoFocus placeholder="Asha Menon" aria-invalid={!!errors.full_name} {...register("full_name")} />
          </Field>

          <Field label="Email" htmlFor="email" required error={errors.email?.message}>
            <Input id="email" type="email" autoComplete="email" placeholder="you@company.test" aria-invalid={!!errors.email} {...register("email")} />
          </Field>

          <Field label="Password" htmlFor="password" required error={errors.password?.message} hint="At least 8 characters.">
            <Input
              id="password"
              type="password"
              autoComplete="new-password"
              placeholder="••••••••"
              aria-invalid={!!errors.password}
              {...register("password")}
            />
          </Field>
        </FieldGroup>

        <FieldGroup title="The company">
          <Field label="Company name" htmlFor="organization_name" required error={errors.organization_name?.message}>
            <Input id="organization_name" placeholder="Acme Traders Pvt Ltd" aria-invalid={!!errors.organization_name} {...register("organization_name")} />
          </Field>

          <Field
            label="Business type"
            htmlFor="organization_type"
            hint="A CA firm can create and manage separate books for each client."
          >
            <Select
              id="organization_type"
              value={organizationType}
              onValueChange={(value) => {
                const typed = value as "STANDALONE" | "CA_FIRM";
                setOrganizationType(typed);
                setValue("organization_type", typed);
              }}
              options={ORGANIZATION_TYPE_OPTIONS}
            />
          </Field>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field label="State" htmlFor="state_code" required error={errors.state_code?.message}>
              <Select
                id="state_code"
                value={stateCode}
                onValueChange={(value) => {
                  setStateCode(value);
                  setValue("state_code", value);
                }}
                options={INDIAN_STATES}
              />
            </Field>

            <Field label="GSTIN" htmlFor="gstin" error={errors.gstin?.message} hint="Optional.">
              <Input id="gstin" placeholder="27AAAAA0000A1Z5" aria-invalid={!!errors.gstin} {...register("gstin")} />
            </Field>
          </div>
        </FieldGroup>

        <Button type="submit" variant="primary" size="lg" fullWidth loading={isSubmitting} className="mt-1">
          Create company &amp; sign in
        </Button>
      </form>
    </AuthShell>
  );
}
