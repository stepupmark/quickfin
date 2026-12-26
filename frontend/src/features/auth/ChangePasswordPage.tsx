import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import { KeyRound } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Alert } from "@/components/ui/Feedback";
import { Field } from "@/components/ui/Field";
import { Input } from "@/components/ui/Input";
import { PageHeader } from "@/components/ui/PageHeader";
import { toast } from "@/components/ui/Toaster";
import { authApi } from "@/features/auth/api";
import { useAuth } from "@/features/auth/AuthProvider";
import { errorMessage, fieldErrors } from "@/lib/errors";

const schema = z.object({
  current_password: z.string().min(1, "Enter your current password."),
  new_password: z.string().min(8, "Use at least 8 characters."),
});

type FormValues = z.infer<typeof schema>;

export default function ChangePasswordPage() {
  const { logout } = useAuth();
  const [changed, setChanged] = useState(false);
  const [signingOut, setSigningOut] = useState(false);

  const { register, handleSubmit, reset, formState } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { current_password: "", new_password: "" },
  });

  const changePassword = useMutation({
    mutationFn: authApi.changePassword,
    onSuccess: () => {
      reset();
      setChanged(true);
      toast.success("Password changed", "Use your new password the next time you sign in.");
    },
    onError: (error) => toast.error("Could not change password", errorMessage(error)),
  });

  // A wrong current password and a rejected new password both come back as 400
  // with field errors (guide §23.7).
  const serverErrors = fieldErrors(changePassword.error);

  async function handleSignOut() {
    setSigningOut(true);
    try {
      await logout();
    } finally {
      setSigningOut(false);
    }
  }

  return (
    <div className="mx-auto flex w-full max-w-xl flex-col gap-6 animate-fade-up">
      <PageHeader
        eyebrow="Account"
        title="Change password"
        description="Replace the password on your own account. It is the counterpart to an admin issuing you a temporary password when you were added."
      />

      <Alert tone="info" title="Signed in with a temporary password?">
        If an admin added you and handed you a temporary password, change it here so only you know it.
      </Alert>

      {changed && (
        <Alert tone="success" title="Password updated">
          <div className="flex flex-col gap-3">
            <span>Your password was changed. You can keep working, or sign in again with the new one.</span>
            <div>
              <Button variant="outline" size="sm" loading={signingOut} onClick={handleSignOut}>
                Sign out and sign back in
              </Button>
            </div>
          </div>
        </Alert>
      )}

      <Card className="p-5 sm:p-6">
        <form
          className="flex flex-col gap-4"
          onSubmit={handleSubmit((values) => changePassword.mutate(values))}
        >
          <Field
            label="Current password"
            required
            error={formState.errors.current_password?.message ?? serverErrors.current_password}
          >
            <Input type="password" autoComplete="current-password" autoFocus {...register("current_password")} />
          </Field>

          <Field
            label="New password"
            required
            hint="At least 8 characters, and not a common password."
            error={formState.errors.new_password?.message ?? serverErrors.new_password}
          >
            <Input type="password" autoComplete="new-password" {...register("new_password")} />
          </Field>

          <div className="mt-1 flex justify-end">
            <Button type="submit" variant="primary" leftIcon={<KeyRound />} loading={changePassword.isPending}>
              Update password
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
}
