import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { MoreHorizontal, Plus, ShieldCheck, UserPlus } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { StatusPill } from "@/components/ui/Badge";
import { Badge } from "@/components/ui/Badge";
import { Button, IconButton } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ConfirmDialog, Dialog, DialogBody, DialogContent, DialogFooter, DialogHeader } from "@/components/ui/Dialog";
import { DataTable, type DataTableColumn } from "@/components/ui/DataTable";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/DropdownMenu";
import { EmptyState } from "@/components/ui/Feedback";
import { Field } from "@/components/ui/Field";
import { Input } from "@/components/ui/Input";
import { PageHeader } from "@/components/ui/PageHeader";
import { Pagination } from "@/components/ui/Pagination";
import { Select } from "@/components/ui/Select";
import { Tooltip } from "@/components/ui/Tooltip";
import { toast } from "@/components/ui/Toaster";
import { useAuth } from "@/features/auth/AuthProvider";
import { membersApi } from "@/features/members/api";
import type { MembershipSummary } from "@/lib/api/types";
import { qk } from "@/lib/api/queryKeys";
import { formatDate } from "@/lib/dates";
import { errorMessage, fieldErrors } from "@/lib/errors";
import { useListView } from "@/hooks/useListView";
import { ROLES, ROLE_DESCRIPTIONS, roleLabel, type Role } from "@/lib/permissions";
import { ROLE_OPTIONS } from "@/lib/options";

const addSchema = z.object({
  email: z.string().min(1, "Enter an email address.").email("Enter a valid email address."),
  full_name: z.string().optional(),
  role: z.enum(["SUPER_ADMIN", "CA_ACCOUNTANT", "BUSINESS_OWNER", "AUDITOR", "VIEWER"]),
  // Optional: only used when the email has no account. Blank means "let the
  // server decide" — but a random password locks the member out, so it is
  // effectively required for a new email.
  password: z
    .string()
    .optional()
    .refine((value) => !value || value.length >= 8, "Use at least 8 characters."),
});

type AddValues = z.infer<typeof addSchema>;

export default function MembersPage() {
  const { isAdmin } = useAuth();
  const queryClient = useQueryClient();
  const list = useListView({ initialFilters: {} });
  const [addOpen, setAddOpen] = useState(false);
  const [pendingRemoval, setPendingRemoval] = useState<MembershipSummary | null>(null);

  const members = useQuery({
    queryKey: qk.members.list(list.params),
    queryFn: () => membersApi.list(list.params),
  });

  function invalidate() {
    void queryClient.invalidateQueries({ queryKey: ["members"] });
  }

  const addMember = useMutation({
    mutationFn: membersApi.add,
    onSuccess: (created) => {
      invalidate();
      toast.success("Member added", `They can now open the books as ${roleLabel(created.role)}.`);
      setAddOpen(false);
    },
    onError: (error) => toast.error("Could not add member", errorMessage(error)),
  });

  const changeRole = useMutation({
    mutationFn: ({ id, role }: { id: string; role: string }) => membersApi.changeRole(id, role),
    onSuccess: () => {
      invalidate();
      toast.success("Role updated");
    },
    onError: (error) => toast.error("Could not change role", errorMessage(error)),
  });

  const removeMember = useMutation({
    mutationFn: (id: string) => membersApi.remove(id),
    onSuccess: () => {
      invalidate();
      toast.success("Member deactivated", "Their record is kept for the audit trail.");
      setPendingRemoval(null);
    },
    onError: (error) => toast.error("Could not remove member", errorMessage(error)),
  });

  const columns: DataTableColumn<MembershipSummary>[] = [
    {
      id: "role",
      header: "Role",
      cell: (row) => (
        <Tooltip content={ROLE_DESCRIPTIONS[row.role as Role] ?? ""}>
          <span className="inline-flex items-center gap-1.5">
            <ShieldCheck className="h-3.5 w-3.5 text-accent" />
            <span className="font-medium text-ink">{roleLabel(row.role)}</span>
          </span>
        </Tooltip>
      ),
    },
    {
      id: "status",
      header: "Status",
      width: "9rem",
      cell: (row) => <StatusPill status={row.is_active ? "active" : "inactive"} />,
    },
    {
      id: "organization",
      header: "Organisation",
      hideBelow: "md",
      cell: (row) => (
        <span className="inline-flex items-center gap-2">
          <span className="text-ink-soft">{row.organization_name}</span>
          {row.organization_type === "CA_FIRM" && <Badge tone="accent">Firm</Badge>}
        </span>
      ),
    },
    {
      id: "joined",
      header: "Joined",
      hideBelow: "lg",
      cell: (row) => <span className="text-muted">{formatDate(row.joined_at ?? row.created_at)}</span>,
    },
    {
      id: "actions",
      header: "",
      align: "right",
      width: "3.5rem",
      cell: (row) =>
        isAdmin && row.is_active ? (
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <IconButton label="Member actions" size="sm" variant="ghost">
                <MoreHorizontal />
              </IconButton>
            </DropdownMenuTrigger>
            <DropdownMenuContent>
              <DropdownMenuLabel>Change role to</DropdownMenuLabel>
              {ROLES.map((role) => (
                <DropdownMenuItem
                  key={role}
                  disabled={role === row.role}
                  onSelect={() => changeRole.mutate({ id: row.id, role })}
                >
                  {roleLabel(role)}
                </DropdownMenuItem>
              ))}
              <DropdownMenuSeparator />
              <DropdownMenuItem destructive onSelect={() => setPendingRemoval(row)}>
                Deactivate member
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        ) : null,
    },
  ];

  return (
    <div className="flex flex-col gap-6 animate-fade-up">
      <PageHeader
        eyebrow="Setup"
        title="Members"
        description="Who can work in this company, and with what role. Reads are open to everyone; only admins may change roles or remove people."
        actions={
          isAdmin && (
            <Button variant="primary" leftIcon={<Plus />} onClick={() => setAddOpen(true)}>
              Add member
            </Button>
          )
        }
        toolbar={
          <Select
            className="w-48"
            value={list.filters.role ?? ""}
            onValueChange={(value) => list.setFilter("role", value)}
            options={[{ value: "", label: "All roles" }, ...ROLE_OPTIONS]}
            emptyLabel="All roles"
          />
        }
      />

      <Card className="overflow-hidden">
        <DataTable
          columns={columns}
          rows={members.data?.results ?? []}
          getRowId={(row) => row.id}
          loading={members.isLoading}
          empty={
            <EmptyState
              icon={<UserPlus />}
              title="Only you are here"
              description="Add colleagues, or an auditor, so they can work in these books."
              action={
                isAdmin && (
                  <Button variant="primary" leftIcon={<Plus />} onClick={() => setAddOpen(true)}>
                    Add member
                  </Button>
                )
              }
            />
          }
        />
        {members.data && members.data.count > 0 && (
          <Pagination
            page={list.page}
            numPages={members.data.num_pages}
            count={members.data.count}
            pageSize={list.pageSize}
            onPageChange={list.setPage}
          />
        )}
      </Card>

      <AddMemberDialog
        open={addOpen}
        onOpenChange={setAddOpen}
        submitting={addMember.isPending}
        serverErrors={fieldErrors(addMember.error)}
        onSubmit={(values) =>
          addMember.mutate({ ...values, password: values.password?.trim() ? values.password : undefined })
        }
      />

      <ConfirmDialog
        open={!!pendingRemoval}
        onOpenChange={(open) => !open && setPendingRemoval(null)}
        title="Deactivate this member?"
        description="They will lose access to this company immediately. Their membership row is kept so the audit trail stays intact."
        confirmLabel="Deactivate"
        tone="danger"
        loading={removeMember.isPending}
        onConfirm={() => pendingRemoval && removeMember.mutate(pendingRemoval.id)}
      />
    </div>
  );
}

function AddMemberDialog({
  open,
  onOpenChange,
  submitting,
  serverErrors,
  onSubmit,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  submitting: boolean;
  serverErrors: Record<string, string>;
  onSubmit: (values: AddValues) => void;
}) {
  const { register, handleSubmit, setValue, watch, reset, formState } = useForm<AddValues>({
    resolver: zodResolver(addSchema),
    defaultValues: { email: "", full_name: "", role: "VIEWER", password: "" },
  });
  const role = watch("role");

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!next) reset();
        onOpenChange(next);
      }}
    >
      <DialogContent size="md">
        <DialogHeader
          title="Add a member"
          description="No invitation email is sent. For a new email, the account is created with the temporary password you set below. If the email already has an account, the password is ignored and only the role is applied."
        />
        <form
          onSubmit={handleSubmit((values) => {
            onSubmit(values);
          })}
        >
          <DialogBody className="flex flex-col gap-4">
            <Field label="Email" required error={formState.errors.email?.message ?? serverErrors.email}>
              <Input autoFocus type="email" placeholder="colleague@company.test" {...register("email")} />
            </Field>

            <Field label="Full name" hint="Optional — used if the account is created here." error={serverErrors.full_name}>
              <Input placeholder="Ravi Kumar" {...register("full_name")} />
            </Field>

            <Field
              label="Temporary password"
              hint="Share this with the member — they'll change it on first sign-in."
              error={formState.errors.password?.message ?? serverErrors.password}
            >
              <Input
                type="password"
                autoComplete="new-password"
                placeholder="At least 8 characters"
                {...register("password")}
              />
            </Field>

            <Field label="Role" required error={serverErrors.role} hint={ROLE_DESCRIPTIONS[role as Role]}>
              <Select value={role} onValueChange={(value) => setValue("role", value as AddValues["role"])} options={ROLE_OPTIONS} />
            </Field>
          </DialogBody>
          <DialogFooter>
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)} disabled={submitting}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" loading={submitting}>
              Add member
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
