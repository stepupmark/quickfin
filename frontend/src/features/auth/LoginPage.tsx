import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { z } from "zod";

import { Alert } from "@/components/ui/Feedback";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Input } from "@/components/ui/Input";
import { toast } from "@/components/ui/Toaster";
import { errorMessage, isApiError } from "@/lib/errors";

import { AuthShell } from "./AuthShell";
import { useAuth } from "./AuthProvider";

const schema = z.object({
  email: z.string().min(1, "Enter your email address.").email("Enter a valid email address."),
  password: z.string().min(1, "Enter your password."),
});

type FormValues = z.infer<typeof schema>;

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [formError, setFormError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { email: "", password: "" },
  });

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      await login(values);
      const redirectTo = (location.state as { from?: string } | null)?.from ?? "/";
      navigate(redirectTo, { replace: true });
    } catch (error) {
      const message = errorMessage(error, "Sign-in failed.");
      setFormError(message);
      if (isApiError(error) && error.details) {
        for (const [field, detail] of Object.entries(error.details)) {
          if (field === "email" || field === "password") {
            setError(field, { message: String(detail) });
          }
        }
      }
      toast.error("Sign-in failed", message);
    }
  });

  return (
    <AuthShell
      eyebrow="Sign in"
      title="Welcome back."
      subtitle="Sign in to open your company, or switch between client books if you work across several."
      footer={
        <>
          New to QuickFin?{" "}
          <Link to="/register" className="font-medium text-primary underline-offset-4 hover:underline">
            Create a company
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
        {formError && <Alert tone="danger" title="Could not sign in">{formError}</Alert>}

        <Field label="Email" htmlFor="email" required error={errors.email?.message}>
          <Input
            id="email"
            type="email"
            autoComplete="email"
            autoFocus
            placeholder="you@company.test"
            aria-invalid={!!errors.email}
            {...register("email")}
          />
        </Field>

        <Field label="Password" htmlFor="password" required error={errors.password?.message}>
          <Input
            id="password"
            type="password"
            autoComplete="current-password"
            placeholder="••••••••"
            aria-invalid={!!errors.password}
            {...register("password")}
          />
        </Field>

        <Button type="submit" variant="primary" size="lg" fullWidth loading={isSubmitting} className="mt-2">
          Sign in
        </Button>
      </form>
    </AuthShell>
  );
}
