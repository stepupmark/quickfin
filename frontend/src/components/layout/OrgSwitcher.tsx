import { useMutation } from "@tanstack/react-query";
import { Building2, Check, ChevronsUpDown, Plus } from "lucide-react";
import { useNavigate } from "react-router-dom";

import { Badge } from "@/components/ui/Badge";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/DropdownMenu";
import { toast } from "@/components/ui/Toaster";
import { useAuth } from "@/features/auth/AuthProvider";
import { errorMessage } from "@/lib/errors";
import { roleLabel } from "@/lib/permissions";

function initials(name: string): string {
  const words = name.trim().split(/\s+/).slice(0, 2);
  return words.map((word) => word.charAt(0).toUpperCase()).join("") || "—";
}

/**
 * The workspace picker. Everything on every screen is scoped to the active
 * organisation, so switching is a first-class action — it sits at the top of
 * the topbar, not buried in a settings page.
 */
export function OrgSwitcher() {
  const { memberships, activeMembership, activeOrganizationId, switchOrganization } = useAuth();
  const navigate = useNavigate();

  const mutation = useMutation({
    mutationFn: (organizationId: string) => switchOrganization(organizationId),
    onSuccess: (_data, organizationId) => {
      const target = memberships.find((m) => m.organization === organizationId);
      toast.success(`Switched to ${target?.organization_name ?? "organisation"}`);
      navigate("/");
    },
    onError: (error) => toast.error("Could not switch organisation", errorMessage(error)),
  });

  if (!activeMembership) {
    return (
      <div className="flex items-center gap-2 rounded-md border border-line bg-surface px-3 py-1.5 text-[13px] text-muted">
        <Building2 className="h-4 w-4" />
        No organisation
      </div>
    );
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        className="group flex max-w-[19rem] items-center gap-2.5 rounded-md border border-line bg-surface px-2.5 py-1.5 text-left transition-colors hover:border-line-strong focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/10"
        aria-label="Switch organisation"
      >
        <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-primary text-[11px] font-semibold text-paper">
          {initials(activeMembership.organization_name)}
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-[13px] font-medium leading-tight text-ink">
            {activeMembership.organization_name}
          </span>
          <span className="block truncate text-[11px] leading-tight text-faint">
            {roleLabel(activeMembership.role)}
            {activeMembership.state_code ? ` · ${activeMembership.state_code}` : ""}
            {activeMembership.base_currency ? ` · ${activeMembership.base_currency}` : ""}
          </span>
        </span>
        <ChevronsUpDown className="h-3.5 w-3.5 shrink-0 text-faint group-hover:text-muted" />
      </DropdownMenuTrigger>

      <DropdownMenuContent className="w-[21rem]">
        <DropdownMenuLabel>Your organisations</DropdownMenuLabel>
        {memberships.map((membership) => {
          const isActive = membership.organization === activeOrganizationId;
          return (
            <DropdownMenuItem
              key={membership.id}
              disabled={isActive || mutation.isPending}
              onSelect={() => {
                if (!isActive) mutation.mutate(membership.organization);
              }}
              className="items-start"
            >
              <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded bg-primary-soft text-[10px] font-semibold text-primary">
                {initials(membership.organization_name)}
              </span>
              <span className="min-w-0 flex-1">
                <span className="flex items-center gap-2">
                  <span className="truncate text-[13px] font-medium text-ink">
                    {membership.organization_name}
                  </span>
                  {membership.organization_type === "CA_FIRM" && (
                    <Badge tone="accent" className="shrink-0">Firm</Badge>
                  )}
                </span>
                <span className="mt-0.5 block text-[11px] text-faint">
                  {roleLabel(membership.role)}
                  {membership.is_active ? "" : " · inactive"}
                </span>
              </span>
              {isActive && <Check className="mt-0.5 h-4 w-4 shrink-0 text-primary" />}
            </DropdownMenuItem>
          );
        })}

        <DropdownMenuSeparator />
        <DropdownMenuItem
          icon={<Plus />}
          onSelect={() => navigate("/setup/organisations")}
        >
          New organisation
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
